"""메인 RAG 체인: Intent 분류 → 검색 → 생성 → 품질 검증 통합. v2"""

from collections.abc import AsyncGenerator
import re

from langchain_core.documents import Document

from app.ai.agents.communication_agent import run_communication_agent, format_communication_answer
from app.ai.agents.orchestrator import classify_intent
from app.ai.chains.chitchat import generate_chitchat
from app.ai.chains.generator import generate_answer, generate_answer_stream
from app.ai.chains.location_handler import (
    _detect_lang,
    _is_location_query,
    _extract_nearby_place,
    _extract_header_keyword,
    _clean_kakao_query,
    _geocode_place,
    _search_kakao_places,
    _strip_lang_suffix,
    _LOCATION_I18N,
)
from app.ai.chains.query_processor import rewrite_with_context
from app.ai.chains.retriever import hybrid_search
from app.ai.chains.messages import (
    FIXED_RESPONSES, get_msg, JUDGE_UNSAFE_MSG, JUDGE_WARNING_MSG,
)
from app.ai.chains.transport_handler import (
    _is_taxi_query,
    _extract_dest_text,
    _extract_nav_origin,
    _get_route,
    _calc_taxi_fare,
    _format_taxi_result,
    _TAXI_I18N,
    _is_transit_fare_query,
    _TRANSIT_FARE_TABLE,
    _is_navigation_query,
    _build_nav_response,
    is_intl_flight_query,
    _INTL_FLIGHT_RESPONSE,
)
from app.ai.chains.tavily_service import is_trend_question, search_tavily
from app.ai.chains.verifier import self_verify, llm_judge
from app.ai.chains.weather_handler import (
    _is_weather_query,
    _is_weather_source_query,
    _get_weather,
    _WEATHER_I18N,
    _extract_city_coords,
    _city_title,
)


_CIRCLED_NUMS = "①②③④⑤⑥⑦⑧⑨"
_NUM_ONLY_RE = re.compile(r"^[1-9]$")


def _resolve_number_answer(question: str, history: list[dict] | None) -> str:
    """'2' → 직전 AI 선택지에서 '② 중식' 텍스트로 치환."""
    if not _NUM_ONLY_RE.match(question.strip()) or not history:
        return question
    idx = int(question.strip()) - 1
    if idx >= len(_CIRCLED_NUMS):
        return question
    marker = _CIRCLED_NUMS[idx]
    for turn in reversed(history):
        if turn.get("role") == "assistant":
            content = turn.get("content", "")
            if marker in content:
                m = re.search(re.escape(marker) + r"\s*(.+?)(?=[①②③④⑤⑥⑦⑧⑨]|\n|$)", content)
                if m:
                    return m.group(1).strip()
            break
    return question


async def _is_high_risk(question: str) -> bool:
    high_risk_keywords = [
        "소송", "고소", "법적", "손해배상", "위법",
        "개인정보", "유출", "비밀번호", "보안",
    ]
    return any(kw in question for kw in high_risk_keywords)


async def run_rag(
    question: str,
    company_code: str,
    conversation_history: list[dict] | None = None,
    location_context: str = "",
    lat: float | None = None,
    lng: float | None = None,
) -> dict:
    """RAG 파이프라인 실행 (동기 응답)."""
    # 언어 지시문을 분리: 검색/장소용은 clean_q, LLM용은 원본 question 유지
    clean_q = _strip_lang_suffix(question)
    question = _resolve_number_answer(question, conversation_history)

    if is_intl_flight_query(clean_q):
        lang = _detect_lang(clean_q)
        return {"answer": _INTL_FLIGHT_RESPONSE.get(lang, _INTL_FLIGHT_RESPONSE["en"]), "sources": [], "intent": "flight_info"}

    if _is_taxi_query(clean_q):
        lang = _detect_lang(clean_q)
        i18n_t = _TAXI_I18N.get(lang, _TAXI_I18N["en"])
        dest_text = _extract_dest_text(clean_q)
        dest_coords = await _geocode_place(dest_text)
        # 출발지: 텍스트 명시("명동역에서") > GPS — 명시 출발지 최우선
        origin_text = _extract_nav_origin(clean_q)
        if origin_text:
            origin_coords = await _geocode_place(origin_text)
            if origin_coords is None and lat is not None and lng is not None:
                origin_coords = (lat, lng)
        elif lat is not None and lng is not None:
            origin_coords = (lat, lng)
        else:
            origin_coords = None
        if origin_coords is None:
            return {"answer": i18n_t["no_gps"], "sources": [], "intent": "taxi"}
        if dest_coords:
            route = await _get_route(origin_coords[0], origin_coords[1], dest_coords[0], dest_coords[1])
            result = _calc_taxi_fare(*route)
            return {"answer": _format_taxi_result(dest_text, result, lang), "sources": [], "intent": "taxi"}
        return {"answer": i18n_t["no_dest"], "sources": [], "intent": "taxi"}

    if _is_transit_fare_query(clean_q):
        lang = _detect_lang(clean_q)
        return {"answer": _TRANSIT_FARE_TABLE.get(lang, _TRANSIT_FARE_TABLE["en"]), "sources": [], "intent": "transit"}

    if _is_navigation_query(clean_q):
        lang = _detect_lang(clean_q)
        answer = await _build_nav_response(clean_q, lat, lng, lang)
        return {"answer": answer, "sources": [], "intent": "navigation"}

    if not _is_weather_source_query(clean_q) and _is_weather_query(clean_q):
        lang = _detect_lang(clean_q)
        i18n = _WEATHER_I18N.get(lang, _WEATHER_I18N["en"])
        city_info = _extract_city_coords(clean_q)
        if city_info:
            city_lat, city_lng, city_name = city_info
            weather = await _get_weather(city_lat, city_lng, lang=lang)
            if weather:
                return {"answer": f"{_city_title(city_name, lang)}\n\n{weather}", "sources": [], "intent": "weather"}
        elif lat is not None and lng is not None:
            weather = await _get_weather(lat, lng, lang=lang)
            if weather:
                return {"answer": f"{i18n['title']}\n\n{weather}", "sources": [], "intent": "weather"}
        return {"answer": i18n["no_gps"], "sources": [], "intent": "weather"}

    if lat is not None and lng is not None and _is_location_query(clean_q):
        lang = _detect_lang(clean_q)
        i18n_loc = _LOCATION_I18N.get(lang, _LOCATION_I18N["en"])
        nearby_place = _extract_nearby_place(clean_q) if lang == "ko" else None
        kakao_query = _clean_kakao_query(clean_q, strip_location_modifiers=True)
        if not kakao_query:
            kakao_query = i18n_loc["fallback_kw"]
        # nearby_place가 검색어와 같으면 위치 접두사가 아닌 검색어 자체 (오타 포함)
        if nearby_place and nearby_place == kakao_query:
            nearby_place = None
        if nearby_place:
            coords = await _geocode_place(nearby_place)
            search_lat, search_lng = coords if coords else (lat, lng)
        else:
            search_lat, search_lng = lat, lng
        kakao_results = await _search_kakao_places(kakao_query, lat=search_lat, lng=search_lng, lang=lang)
        if kakao_results:
            header_kw = _extract_header_keyword(clean_q)
            if nearby_place and nearby_place != header_kw:
                display = f"{nearby_place} {i18n_loc['near']} {header_kw}"
                note = f"_({i18n_loc['dist_note'].format(place=nearby_place)})_\n\n"
            else:
                display = header_kw
                note = ""
            return {
                "answer": f"📍 **{display}** {i18n_loc['result']}\n{note}" + kakao_results,
                "sources": [{"content": kakao_results[:200], "source": "kakao_local_api"}],
                "intent": "rag",
            }

    if _is_location_query(clean_q):
        lang = _detect_lang(clean_q)
        i18n_loc = _LOCATION_I18N.get(lang, _LOCATION_I18N["en"])
        place = _extract_nearby_place(clean_q) if lang == "ko" else None
        if place:
            coords = await _geocode_place(place)
            if coords:
                kakao_query = _clean_kakao_query(clean_q, strip_location_modifiers=True)
                kakao_results = await _search_kakao_places(kakao_query, lat=coords[0], lng=coords[1], lang=lang)
                if kakao_results:
                    header_kw = _extract_header_keyword(clean_q)
                    display = f"{place} {i18n_loc['near']} {header_kw}"
                    note = f"_({i18n_loc['dist_note'].format(place=place)})_\n\n"
                    return {
                        "answer": f"📍 **{display}** {i18n_loc['result']}\n{note}" + kakao_results,
                        "sources": [{"content": kakao_results[:200], "source": "kakao_local_api"}],
                        "intent": "rag",
                    }
        else:
            header_kw = _extract_header_keyword(clean_q)
            ask = i18n_loc["ask"].format(kw=header_kw)
            return {"answer": ask, "sources": [], "intent": "rag"}

    working_q = f"[User context: {location_context}]\n\n{question}" if location_context else question
    intent, clarifying_question = await classify_intent(working_q)

    if intent == "communication":
        result = await run_communication_agent(question)
        return {"answer": format_communication_answer(result), "sources": [], "intent": intent}

    if intent == "chitchat":
        answer = await generate_chitchat(question, date_context=location_context)
        return {"answer": answer, "sources": [], "intent": intent}

    if intent in FIXED_RESPONSES:
        return {"answer": get_msg(intent, question), "sources": [], "intent": intent}

    search_query = question
    if conversation_history:
        search_query = await rewrite_with_context(question, conversation_history)

    if _is_location_query(question) and lat is not None and lng is not None:
        kakao_query = _clean_kakao_query(search_query)
        lang = _detect_lang(question)
        kakao_results = await _search_kakao_places(kakao_query, lat=lat, lng=lng, lang=lang)
        if kakao_results:
            i18n = _LOCATION_I18N.get(lang, _LOCATION_I18N["en"])
            header = f"**{kakao_query}** {i18n['result']}\n\n"
            return {
                "answer": header + kakao_results,
                "sources": [{"content": kakao_results[:200], "source": "kakao_local_api"}],
                "intent": intent,
            }

    # [Hard Trigger] is_trend_question 게이트 제거 — Tavily 항상 최우선 시도
    print(f"[RAG] Tavily hard-trigger: is_trend={is_trend_question(search_query)} query={search_query[:60]}", flush=True)
    tavily_context = await search_tavily(search_query)
    if tavily_context:
        lang = _detect_lang(question)
        _TAVILY_PREFIX = {
            "en": "Web search results (use this to answer; respond ENTIRELY in English):\n\n",
            "ja": "ウェブ検索結果（日本語のみで回答してください）：\n\n",
            "zh": "网络搜索结果（请完全用中文回答）：\n\n",
            "th": "ผลการค้นหาเว็บ (กรุณาตอบเป็นภาษาไทยทั้งหมด):\n\n",
            "vi": "Kết quả tìm kiếm web (hãy trả lời hoàn toàn bằng tiếng Việt):\n\n",
            "ko": "[실시간 웹 검색 참고자료 — 구체적인 정보가 있으면 자신 있게 안내한다. 단, 시스템에 고정된 팩트(영업시간·요금 등)가 있으면 검색 결과보다 시스템 팩트를 반드시 우선 적용한다.]\n\n",
        }
        web_prefix = _TAVILY_PREFIX.get(lang, _TAVILY_PREFIX["ko"])
        prefixed = f"{web_prefix}{tavily_context}"
        tavily_doc = Document(page_content=prefixed, metadata={"source": "tavily_web"})
        answer = await generate_answer(working_q, [tavily_doc], company_code, conversation_history)
        return {
            "answer": answer,
            "sources": [{"content": tavily_context[:200], "source": "tavily_web"}],
            "intent": "trend",
        }
    print("[RAG] Tavily returned None — ChromaDB fallback", flush=True)

    documents = await hybrid_search(search_query, company_code)

    if documents:
        top_score = documents[0].metadata.get("_relevance_score", 0.0)
        if top_score < 0.75:
            is_relevant = await self_verify(question, documents)
            if not is_relevant:
                documents = []

    answer = await generate_answer(working_q, documents, company_code, conversation_history)

    if await _is_high_risk(question):
        is_safe = await llm_judge(question, answer, documents)
        if not is_safe:
            answer = JUDGE_UNSAFE_MSG

    sources = [
        {"content": doc.page_content[:200], "source": doc.metadata.get("source", "")}
        for doc in documents
    ]

    return {"answer": answer, "sources": sources, "intent": intent}


async def run_rag_stream(
    question: str,
    company_code: str,
    conversation_history: list[dict] | None = None,
    location_context: str = "",
    lat: float | None = None,
    lng: float | None = None,
) -> AsyncGenerator[str, None]:
    """RAG 파이프라인 실행 (SSE 스트리밍)."""
    clean_q = _strip_lang_suffix(question)
    question = _resolve_number_answer(question, conversation_history)

    if is_intl_flight_query(clean_q):
        lang = _detect_lang(clean_q)
        yield _INTL_FLIGHT_RESPONSE.get(lang, _INTL_FLIGHT_RESPONSE["en"])
        return

    if _is_taxi_query(clean_q):
        lang = _detect_lang(clean_q)
        i18n_t = _TAXI_I18N.get(lang, _TAXI_I18N["en"])
        dest_text = _extract_dest_text(clean_q)
        dest_coords = await _geocode_place(dest_text)
        # 출발지: 텍스트 명시("명동역에서") > GPS — 명시 출발지 최우선
        origin_text = _extract_nav_origin(clean_q)
        if origin_text:
            origin_coords = await _geocode_place(origin_text)
            if origin_coords is None and lat is not None and lng is not None:
                origin_coords = (lat, lng)
        elif lat is not None and lng is not None:
            origin_coords = (lat, lng)
        else:
            origin_coords = None
        if origin_coords is None:
            yield i18n_t["no_gps"]
            return
        if dest_coords:
            route = await _get_route(origin_coords[0], origin_coords[1], dest_coords[0], dest_coords[1])
            result = _calc_taxi_fare(*route)
            yield _format_taxi_result(dest_text, result, lang)
        else:
            yield i18n_t["no_dest"]
        return

    if _is_transit_fare_query(clean_q):
        lang = _detect_lang(clean_q)
        yield _TRANSIT_FARE_TABLE.get(lang, _TRANSIT_FARE_TABLE["en"])
        return

    if _is_navigation_query(clean_q):
        lang = _detect_lang(clean_q)
        yield await _build_nav_response(clean_q, lat, lng, lang)
        return

    if not _is_weather_source_query(clean_q) and _is_weather_query(clean_q):
        lang = _detect_lang(clean_q)
        i18n = _WEATHER_I18N.get(lang, _WEATHER_I18N["en"])
        city_info = _extract_city_coords(clean_q)
        if city_info:
            city_lat, city_lng, city_name = city_info
            weather = await _get_weather(city_lat, city_lng, lang=lang)
            if weather:
                yield f"{_city_title(city_name, lang)}\n\n{weather}"
                return
        elif lat is not None and lng is not None:
            weather = await _get_weather(lat, lng, lang=lang)
            if weather:
                yield f"{i18n['title']}\n\n{weather}"
                return
        yield i18n["no_gps"]
        return

    if lat is not None and lng is not None and _is_location_query(clean_q):
        lang = _detect_lang(clean_q)
        i18n_loc = _LOCATION_I18N.get(lang, _LOCATION_I18N["en"])
        nearby_place = _extract_nearby_place(clean_q) if lang == "ko" else None
        kakao_query = _clean_kakao_query(clean_q, strip_location_modifiers=True)
        if not kakao_query:
            kakao_query = i18n_loc["fallback_kw"]
        # nearby_place가 검색어와 같으면 위치 접두사가 아닌 검색어 자체 (오타 포함)
        if nearby_place and nearby_place == kakao_query:
            nearby_place = None
        if nearby_place:
            coords = await _geocode_place(nearby_place)
            search_lat, search_lng = coords if coords else (lat, lng)
        else:
            search_lat, search_lng = lat, lng
        kakao_results = await _search_kakao_places(kakao_query, lat=search_lat, lng=search_lng, lang=lang)
        if kakao_results:
            header_kw = _extract_header_keyword(clean_q)
            if nearby_place and nearby_place != header_kw:
                display = f"{nearby_place} {i18n_loc['near']} {header_kw}"
                note = f"_({i18n_loc['dist_note'].format(place=nearby_place)})_\n\n"
            else:
                display = header_kw
                note = ""
            yield f"📍 **{display}** {i18n_loc['result']}\n{note}" + kakao_results
            return

    if _is_location_query(clean_q):
        lang = _detect_lang(clean_q)
        i18n_loc = _LOCATION_I18N.get(lang, _LOCATION_I18N["en"])
        place = _extract_nearby_place(clean_q) if lang == "ko" else None
        if place:
            coords = await _geocode_place(place)
            if coords:
                kakao_query = _clean_kakao_query(clean_q, strip_location_modifiers=True)
                kakao_results = await _search_kakao_places(kakao_query, lat=coords[0], lng=coords[1], lang=lang)
                if kakao_results:
                    header_kw = _extract_header_keyword(clean_q)
                    display = f"{place} {i18n_loc['near']} {header_kw}"
                    note = f"_({i18n_loc['dist_note'].format(place=place)})_\n\n"
                    yield f"📍 **{display}** {i18n_loc['result']}\n{note}" + kakao_results
                    return
        else:
            header_kw = _extract_header_keyword(clean_q)
            ask = i18n_loc["ask"].format(kw=header_kw)
            yield ask
            return

    working_q = f"[User context: {location_context}]\n\n{question}" if location_context else question
    intent, clarifying_question = await classify_intent(working_q)

    if intent == "communication":
        result = await run_communication_agent(question)
        yield format_communication_answer(result)
        yield {"__intent__": intent}
        return

    if intent == "chitchat":
        answer = await generate_chitchat(question, date_context=location_context)
        yield answer
        yield {"__intent__": intent}
        return

    if intent in FIXED_RESPONSES:
        yield get_msg(intent, question)
        yield {"__intent__": intent}
        return

    search_query = question
    if conversation_history:
        search_query = await rewrite_with_context(question, conversation_history)

    # [Hard Trigger] is_trend_question 게이트 제거 — Tavily 항상 최우선 시도
    print(f"[RAG stream] Tavily hard-trigger: is_trend={is_trend_question(search_query)} query={search_query[:60]}", flush=True)
    tavily_context = await search_tavily(search_query)
    if tavily_context:
        lang = _detect_lang(question)
        _TAVILY_PREFIX = {
            "en": "Web search results (use this to answer; respond ENTIRELY in English):\n\n",
            "ja": "ウェブ検索結果（日本語のみで回答してください）：\n\n",
            "zh": "网络搜索结果（请完全用中文回答）：\n\n",
            "th": "ผลการค้นหาเว็บ (กรุณาตอบเป็นภาษาไทยทั้งหมด):\n\n",
            "vi": "Kết quả tìm kiếm web (hãy trả lời hoàn toàn bằng tiếng Việt):\n\n",
            "ko": "[실시간 웹 검색 참고자료 — 구체적인 정보가 있으면 자신 있게 안내한다. 단, 시스템에 고정된 팩트(영업시간·요금 등)가 있으면 검색 결과보다 시스템 팩트를 반드시 우선 적용한다.]\n\n",
        }
        web_prefix = _TAVILY_PREFIX.get(lang, _TAVILY_PREFIX["ko"])
        prefixed = f"{web_prefix}{tavily_context}"
        tavily_doc = Document(page_content=prefixed, metadata={"source": "tavily_web"})
        async for chunk in generate_answer_stream(working_q, [tavily_doc], company_code, conversation_history):
            yield chunk
        yield {"__intent__": "trend"}
        return
    print("[RAG stream] Tavily returned None — ChromaDB fallback", flush=True)

    documents = await hybrid_search(search_query, company_code)

    if documents:
        top_score = documents[0].metadata.get("_relevance_score", 0.0)
        if top_score < 0.75:
            is_relevant = await self_verify(question, documents)
            if not is_relevant:
                documents = []

    if _is_location_query(question) and lat is not None and lng is not None:
        kakao_query = _clean_kakao_query(search_query)
        lang = _detect_lang(question)
        kakao_results = await _search_kakao_places(kakao_query, lat=lat, lng=lng, lang=lang)
        if kakao_results:
            i18n = _LOCATION_I18N.get(lang, _LOCATION_I18N["en"])
            yield f"**{kakao_query}** {i18n['result']}\n\n" + kakao_results
            yield {"__intent__": intent}
            return

    if await _is_high_risk(question):
        answer = await generate_answer(working_q, documents, company_code, conversation_history)
        is_safe = await llm_judge(question, answer, documents)
        if not is_safe:
            yield JUDGE_UNSAFE_MSG
        else:
            yield answer
        yield {"__intent__": intent}
        return

    full_answer = ""
    async for chunk in generate_answer_stream(working_q, documents, company_code, conversation_history):
        full_answer += chunk
        yield chunk

    if await _is_high_risk(question):
        is_safe = await llm_judge(question, full_answer, documents)
        if not is_safe:
            yield JUDGE_WARNING_MSG

    yield {"__intent__": intent}
