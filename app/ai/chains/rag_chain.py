"""메인 RAG 체인: Intent 분류 → 검색 → 생성 → 품질 검증 통합. v2"""

from collections.abc import AsyncGenerator
from datetime import datetime, timezone, timedelta

_KST = timezone(timedelta(hours=9))
import math
import os
import re

import httpx
from langchain_core.documents import Document

from app.ai.agents.communication_agent import run_communication_agent, format_communication_answer
from app.ai.agents.orchestrator import classify_intent
from app.ai.chains.chitchat import generate_chitchat
from app.ai.chains.generator import generate_answer, generate_answer_stream
from app.ai.chains.query_processor import rewrite_with_context
from app.ai.chains.retriever import hybrid_search
from app.ai.chains.messages import (
    FIXED_RESPONSES, get_msg, JUDGE_UNSAFE_MSG, JUDGE_WARNING_MSG,
)
from app.ai.chains.verifier import self_verify, llm_judge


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


async def run_rag(
    question: str,
    company_code: str,
    conversation_history: list[dict] | None = None,
    location_context: str = "",
    lat: float | None = None,
    lng: float | None = None,
) -> dict:
    """RAG 파이프라인 실행 (동기 응답)."""
    question = _resolve_number_answer(question, conversation_history)
    # 택시 요금 쿼리 → OSRM 경로 + 서울 표준 요금 계산
    if _is_taxi_query(question):
        lang = _detect_lang(question)
        i18n_t = _TAXI_I18N.get(lang, _TAXI_I18N["en"])
        if lat is None or lng is None:
            return {"answer": i18n_t["no_gps"], "sources": [], "intent": "rag"}
        dest_text = _extract_dest_text(question)
        dest_coords = await _geocode_place(dest_text)
        if dest_coords:
            route = await _get_route(lat, lng, dest_coords[0], dest_coords[1])
            result = _calc_taxi_fare(*route)
            return {"answer": _format_taxi_result(dest_text, result, lang), "sources": [], "intent": "rag"}
        return {"answer": i18n_t["no_dest"], "sources": [], "intent": "rag"}

    # 대중교통 요금 쿼리 → 하드코딩 요금표 반환
    if _is_transit_fare_query(question):
        lang = _detect_lang(question)
        return {"answer": _TRANSIT_FARE_TABLE.get(lang, _TRANSIT_FARE_TABLE["en"]), "sources": [], "intent": "rag"}

    # 길찾기 쿼리 → Google Maps / Naver Maps 딥링크 생성
    if _is_navigation_query(question):
        lang = _detect_lang(question)
        answer = await _build_nav_response(question, lat, lng, lang)
        return {"answer": answer, "sources": [], "intent": "rag"}

    # 날씨 쿼리 → GPS 필수 (지역마다 다름)
    if _is_weather_query(question):
        lang = _detect_lang(question)
        i18n = _WEATHER_I18N.get(lang, _WEATHER_I18N["en"])
        if lat is not None and lng is not None:
            weather = await _get_weather(lat, lng, lang=lang)
            if weather:
                return {"answer": f"{i18n['title']}\n\n{weather}", "sources": [], "intent": "rag"}
        return {"answer": i18n["no_gps"], "sources": [], "intent": "rag"}

    # GPS 좌표 + 장소 쿼리 → classify_intent 스킵, 카카오 로컬 직접 검색
    if lat is not None and lng is not None and _is_location_query(question):
        nearby_place = _extract_nearby_place(question)
        if nearby_place:
            coords = await _geocode_place(nearby_place)
            search_lat, search_lng = coords if coords else (lat, lng)
        else:
            search_lat, search_lng = lat, lng
        kakao_query = _clean_kakao_query(question, strip_location_modifiers=True)
        if not kakao_query or len(kakao_query) <= 2:
            kakao_query = "맛집"
        kakao_results = await _search_kakao_places(kakao_query, lat=search_lat, lng=search_lng)
        if kakao_results:
            header_kw = _extract_header_keyword(question)
            if nearby_place:
                display = f"{nearby_place} 근처 {header_kw}"
                note = f"_(거리는 {nearby_place} 기준이에요)_\n\n"
            else:
                display = header_kw
                note = ""
            return {
                "answer": f"📍 **{display}** 검색 결과예요! 🗺️\n{note}" + kakao_results,
                "sources": [{"content": kakao_results[:200], "source": "kakao_local_api"}],
                "intent": "rag",
            }
        # Kakao 검색 실패 → RAG/LLM으로 폴백 (일반 정보 질문일 수 있음)

    # GPS 없이 장소명만 있는 경우 → 지오코딩 후 카카오 검색
    if _is_location_query(question):
        place = _extract_nearby_place(question)
        if place:
            coords = await _geocode_place(place)
            if coords:
                kakao_query = _clean_kakao_query(question, strip_location_modifiers=True)
                kakao_results = await _search_kakao_places(kakao_query, lat=coords[0], lng=coords[1])
                if kakao_results:
                    header_kw = _extract_header_keyword(question)
                    return {
                        "answer": f"📍 **{place} 근처 {header_kw}** 검색 결과예요! 🗺️\n_(거리는 {place} 기준이에요)_\n\n" + kakao_results,
                        "sources": [{"content": kakao_results[:200], "source": "kakao_local_api"}],
                        "intent": "rag",
                    }
        else:
            # GPS도 없고 장소명도 없음 → 지역을 되물음
            header_kw = _extract_header_keyword(question)
            lang = _detect_lang(question)
            if lang == "ko":
                ask = f"어느 동네 근처인지 알려주시면 바로 찾아드릴게요! 😊\n예) **홍대 {header_kw}**, **강남 {header_kw}**"
            else:
                ask = f"Which neighborhood? Tell me and I'll search right away! 😊\nTry: **Hongdae {header_kw}**, **Gangnam {header_kw}**"
            return {"answer": ask, "sources": [], "intent": "rag"}

    working_q = f"[User context: {location_context}]\n\n{question}" if location_context else question
    intent, clarifying_question = await classify_intent(working_q)

    if intent == "communication":
        result = await run_communication_agent(question)
        return {"answer": format_communication_answer(result), "sources": [], "intent": intent}

    if intent == "chitchat":
        answer = await generate_chitchat(question)
        return {"answer": answer, "sources": [], "intent": intent}

    if intent in FIXED_RESPONSES:
        return {"answer": get_msg(intent, question), "sources": [], "intent": intent}

    # 멀티턴 컨텍스트 rewrite
    search_query = question
    if conversation_history:
        search_query = await rewrite_with_context(question, conversation_history)

    # 장소 검색 쿼리 → GPS 있을 때만 카카오 API 직접 반환 (LLM URL 드랍 우회)
    if _is_location_query(question) and lat is not None and lng is not None:
        kakao_query = _clean_kakao_query(search_query)
        kakao_results = await _search_kakao_places(kakao_query, lat=lat, lng=lng)
        if kakao_results:
            header = f"**{kakao_query}** 검색 결과예요! 🗺️\n\n"
            answer = header + kakao_results
            return {"answer": answer, "sources": [{"content": kakao_results[:200], "source": "kakao_local_api"}], "intent": intent}

    documents = await hybrid_search(search_query, company_code)

    # Self-Verifier: 문서가 있을 때만 관련성 판정
    # 문서가 없어도 시스템 프롬프트 기반 지식(한국 문화·표현 등)으로 답변 가능
    if documents:
        is_relevant = await self_verify(question, documents)
        if not is_relevant:
            documents = []  # 관련 없는 문서는 제거하고 LLM 자체 지식으로 답변

    answer = await generate_answer(
        working_q, documents, company_code, conversation_history
    )

    # LLM Judge: 고위험 답변만 검증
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
    question = _resolve_number_answer(question, conversation_history)
    # 택시 요금 쿼리 → OSRM 경로 + 서울 표준 요금 계산
    if _is_taxi_query(question):
        lang = _detect_lang(question)
        i18n_t = _TAXI_I18N.get(lang, _TAXI_I18N["en"])
        if lat is None or lng is None:
            yield i18n_t["no_gps"]
            return
        dest_text = _extract_dest_text(question)
        dest_coords = await _geocode_place(dest_text)
        if dest_coords:
            route = await _get_route(lat, lng, dest_coords[0], dest_coords[1])
            result = _calc_taxi_fare(*route)
            yield _format_taxi_result(dest_text, result, lang)
        else:
            yield i18n_t["no_dest"]
        return

    # 대중교통 요금 쿼리 → 하드코딩 요금표 반환
    if _is_transit_fare_query(question):
        lang = _detect_lang(question)
        yield _TRANSIT_FARE_TABLE.get(lang, _TRANSIT_FARE_TABLE["en"])
        return

    # 길찾기 쿼리 → Google Maps / Naver Maps 딥링크 생성
    if _is_navigation_query(question):
        lang = _detect_lang(question)
        yield await _build_nav_response(question, lat, lng, lang)
        return

    # 날씨 쿼리 → GPS 필수
    if _is_weather_query(question):
        lang = _detect_lang(question)
        i18n = _WEATHER_I18N.get(lang, _WEATHER_I18N["en"])
        if lat is not None and lng is not None:
            weather = await _get_weather(lat, lng, lang=lang)
            if weather:
                yield f"{i18n['title']}\n\n{weather}"
                return
        yield i18n["no_gps"]
        return

    # GPS 좌표 + 장소 쿼리 → classify_intent 스킵, 카카오 로컬 직접 검색
    if lat is not None and lng is not None and _is_location_query(question):
        nearby_place = _extract_nearby_place(question)
        if nearby_place:
            coords = await _geocode_place(nearby_place)
            search_lat, search_lng = coords if coords else (lat, lng)
        else:
            search_lat, search_lng = lat, lng
        kakao_query = _clean_kakao_query(question, strip_location_modifiers=True)
        if not kakao_query or len(kakao_query) <= 2:
            kakao_query = "맛집"
        kakao_results = await _search_kakao_places(kakao_query, lat=search_lat, lng=search_lng)
        if kakao_results:
            header_kw = _extract_header_keyword(question)
            if nearby_place:
                display = f"{nearby_place} 근처 {header_kw}"
                note = f"_(거리는 {nearby_place} 기준이에요)_\n\n"
            else:
                display = header_kw
                note = ""
            yield f"📍 **{display}** 검색 결과예요! 🗺️\n{note}" + kakao_results
            return
        # Kakao 검색 실패 → RAG/LLM으로 폴백 (일반 정보 질문일 수 있음)

    # GPS 없이 장소명만 있는 경우 → 지오코딩 후 카카오 검색
    if _is_location_query(question):
        place = _extract_nearby_place(question)
        if place:
            coords = await _geocode_place(place)
            if coords:
                kakao_query = _clean_kakao_query(question, strip_location_modifiers=True)
                kakao_results = await _search_kakao_places(kakao_query, lat=coords[0], lng=coords[1])
                if kakao_results:
                    header_kw = _extract_header_keyword(question)
                    yield f"📍 **{place} 근처 {header_kw}** 검색 결과예요! 🗺️\n_(거리는 {place} 기준이에요)_\n\n" + kakao_results
                    return
        else:
            # GPS도 없고 장소명도 없음 → 지역을 되물음
            header_kw = _extract_header_keyword(question)
            lang = _detect_lang(question)
            if lang == "ko":
                yield f"어느 동네 근처인지 알려주시면 바로 찾아드릴게요! 😊\n예) **홍대 {header_kw}**, **강남 {header_kw}**"
            else:
                yield f"Which neighborhood? Tell me and I'll search right away! 😊\nTry: **Hongdae {header_kw}**, **Gangnam {header_kw}**"
            return

    working_q = f"[User context: {location_context}]\n\n{question}" if location_context else question
    intent, clarifying_question = await classify_intent(working_q)

    if intent == "communication":
        result = await run_communication_agent(question)
        yield format_communication_answer(result)
        return

    if intent == "chitchat":
        answer = await generate_chitchat(question)
        yield answer
        return

    if intent in FIXED_RESPONSES:
        yield get_msg(intent, question)
        return

    # 멀티턴 컨텍스트 rewrite
    search_query = question
    if conversation_history:
        search_query = await rewrite_with_context(question, conversation_history)

    documents = await hybrid_search(search_query, company_code)

    # Self-Verifier: 문서가 있을 때만 관련성 판정
    if documents:
        is_relevant = await self_verify(question, documents)
        if not is_relevant:
            documents = []

    # Self-Verifier 통과 후 카카오 실시간 장소 결과 주입 (GPS 있을 때만)
    if _is_location_query(question) and lat is not None and lng is not None:
        kakao_results = await _search_kakao_places(search_query, lat=lat, lng=lng)
        if kakao_results:
            documents = [Document(
                page_content=f"[실시간 장소 검색 결과 - 카카오맵]\n{kakao_results}",
                metadata={"source": "kakao_local_api"}
            )] + documents

    # 고위험 질문 → 스트리밍 억제 후 LLM Judge 사전 검증
    if await _is_high_risk(question):
        answer = await generate_answer(
            working_q, documents, company_code, conversation_history
        )
        is_safe = await llm_judge(question, answer, documents)
        if not is_safe:
            yield JUDGE_UNSAFE_MSG
        else:
            yield answer
        return

    # 일반 질문 → SSE 스트리밍 + 사후 LLM Judge 검증
    full_answer = ""
    async for chunk in generate_answer_stream(
        working_q, documents, company_code, conversation_history
    ):
        full_answer += chunk
        yield chunk

    # 스트리밍 완료 후 사후 검증 — 문제 발견 시 정정 메시지 전송
    is_safe = await llm_judge(question, full_answer, documents)
    if not is_safe:
        yield JUDGE_WARNING_MSG



_LOCATION_KEYWORDS = [
    "맛집", "카페", "음식점", "술집", "근처",
    "먹을", "갈 곳", "restaurant", "cafe", "nearby", "where to eat",
]

_KAKAO_API_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
_KAKAO_ADDRESS_API_URL = "https://dapi.kakao.com/v2/local/search/address.json"
_KAKAO_REST_API_KEY = os.getenv("KAKAO_REST_API_KEY", "")

_REQUEST_VERBS = [
    "알려줘요", "알려줘", "알려주세요",
    "추천해줘요", "추천해줘", "추천해주세요",
    "찾아줘요", "찾아줘", "찾아주세요",
    "어디야", "어디 있어", "있어?", "있나요", "알려줄래",
]
_LOCATION_MODIFIERS = ["근처", "주변", "인근", "가까운", "nearby", "near me"]

# Kakao Local API category codes
_KAKAO_CATEGORY_MAP = {
    "맛집": "FD6", "식당": "FD6", "음식점": "FD6", "레스토랑": "FD6",
    "술집": "FD6", "포장마차": "FD6", "치킨": "FD6", "피자": "FD6",
    "카페": "CE7", "커피": "CE7", "coffee": "CE7", "cafe": "CE7",
    "restaurant": "FD6", "food": "FD6",
}


def _get_category_code(query: str) -> str | None:
    lower = query.lower()
    for kw, code in _KAKAO_CATEGORY_MAP.items():
        if kw in lower:
            return code
    return None


def _clean_kakao_query(query: str, strip_location_modifiers: bool = False) -> str:
    for verb in _REQUEST_VERBS:
        query = query.replace(verb, "")
    if strip_location_modifiers:
        for mod in _LOCATION_MODIFIERS:
            query = query.replace(mod, "")
    return query.strip()


_INFO_KEYWORDS = ["기준", "방법", "뜻", "의미", "이유", "차이", "종류", "설명", "what is", "how to", "why"]

def _is_location_query(question: str) -> bool:
    if not any(kw in question for kw in _LOCATION_KEYWORDS):
        return False
    if any(kw in question for kw in _INFO_KEYWORDS):
        return False
    return True


def _extract_header_keyword(question: str) -> str:
    """헤더 표시용 카테고리 키워드 추출 (e.g. '맛집 추천해줘요' → '맛집')."""
    lower = question.lower()
    for kw in _KAKAO_CATEGORY_MAP:
        if kw in lower:
            return kw
    cleaned = _clean_kakao_query(question, strip_location_modifiers=True)
    return cleaned if cleaned else "맛집"


_PLACE_STRIP_PARTICLES = ["은요", "는요", "이요", "있어요", "있나요", "있어", "에서", "에", "요",
                          "놀러가려는데", "놀러가는데", "가려는데", "가는데", "갈건데", "갈거야"]
_NON_PLACE_ROOTS = {"어디", "여기", "거기", "저기", "이곳", "저곳", "where", "here", "there"}
_KO_JOSA = re.compile(r"[은는이가을를에서도만으로]$")
# "X 가려는데/놀러가려는데" 패턴에서 목적지 X 추출
_DESTINATION_VERB_RE = re.compile(
    r'(\S{2,8}?)\s*(?:놀러가려는데|놀러가는데|여행가려는데|방문하려는데|가려는데|갈건데|갈거야|갈거에요|갈예정인데)'
)

def _extract_nearby_place(question: str) -> str | None:
    """질문에서 장소명 추출.
    '경복궁 근처 맛집' → '경복궁', '정림동 맛집은요?' → '정림동', '맛집 추천해줘요' → None
    '송도 놀러가려는데 맛집' → '송도' (목적지 우선)
    여기는/거기는 등 지시대명사+조사는 장소명이 아님 → None
    """
    # 목적지 패턴 우선: "X 가려는데" → X가 가는 곳
    dest_match = _DESTINATION_VERB_RE.search(question)
    if dest_match:
        dest = dest_match.group(1).strip()
        root = _KO_JOSA.sub("", dest)
        if root not in _NON_PLACE_ROOTS and len(root) >= 2:
            return dest

    text = question
    # 복합 동사를 먼저 제거해야 '추천해줘'가 분해되기 전에 통째로 제거됨
    for verb in _REQUEST_VERBS:
        text = text.replace(verb, " ")
    for kw in _LOCATION_KEYWORDS:
        text = text.replace(kw, " ")
    for mod in _LOCATION_MODIFIERS:
        text = text.replace(mod, " ")
    for particle in _PLACE_STRIP_PARTICLES:
        text = text.replace(particle, " ")
    text = re.sub(r"[?!.,]", " ", text).strip()
    words = []
    for w in text.split():
        if len(w) < 2:
            continue
        root = _KO_JOSA.sub("", w)
        if root in _NON_PLACE_ROOTS or w in _NON_PLACE_ROOTS:
            continue
        # 동사 어미로 끝나는 단어는 장소명이 아님 (해줘, 해주세, 세요 등)
        if re.search(r"(?:줘|해|주세|세요)$", root):
            continue
        words.append(w)
    return words[0] if words else None


_KAKAO_CATEGORY_API_URL = "https://dapi.kakao.com/v2/local/search/category.json"


def _naver_search_url(query: str) -> str:
    from urllib.parse import quote
    return f"https://map.naver.com/v5/search/{quote(query)}"


def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    R = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * R * math.asin(math.sqrt(a)))


async def _search_kakao_places(query: str, lat: float | None = None, lng: float | None = None) -> str:
    if not _KAKAO_REST_API_KEY:
        return ""
    try:
        cat_code = _get_category_code(query)
        docs: list = []

        # GPS + 카테고리 → Category Search API (반경 내 전체 결과, 거리순)
        if lat is not None and lng is not None and cat_code:
            for radius in (1000, 2000):
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        _KAKAO_CATEGORY_API_URL,
                        params={
                            "category_group_code": cat_code,
                            "x": lng, "y": lat,
                            "radius": radius, "size": 5, "sort": "distance",
                        },
                        headers={"Authorization": f"KakaoAK {_KAKAO_REST_API_KEY}"},
                    )
                docs = resp.json().get("documents", [])
                if docs:
                    break
        else:
            # GPS 없거나 카테고리 매핑 없음 → 키워드 검색
            params: dict = {"query": query, "size": 5}
            if lat is not None and lng is not None:
                params["x"] = lng
                params["y"] = lat
                params["radius"] = 2000
                params["sort"] = "distance"
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    _KAKAO_API_URL,
                    params=params,
                    headers={"Authorization": f"KakaoAK {_KAKAO_REST_API_KEY}"},
                )
            docs = resp.json().get("documents", [])

        if not docs:
            return ""
        docs = [d for d in docs if "배달" not in d.get("place_name", "") and "배달" not in d.get("category_name", "")]
        if not docs:
            return ""
        lines = []
        place_data = []
        for d in docs:
            name = d.get("place_name", "")
            addr = d.get("road_address_name") or d.get("address_name", "")
            cat = d.get("category_group_name", "")
            phone = d.get("phone", "")
            url = d.get("place_url", "").replace("http://", "https://")
            dist = d.get("distance", "")
            dist_str = f" — {dist}m" if dist else ""
            line = f"- {name}{dist_str} ({cat})\n  주소: {addr}\n  전화: {phone}"
            if url:
                line += f"\n  카카오맵: {url}"
            lines.append(line)
            if d.get("y") and d.get("x"):
                place_data.append({
                    "name": name, "addr": addr,
                    "lat": float(d["y"]), "lng": float(d["x"]),
                    "url": url, "dist": dist,
                })
        text = "\n".join(lines)
        if place_data:
            import json as _json
            text += f"\n<!--PLACES:{_json.dumps(place_data, ensure_ascii=False)}-->"
        return text
    except Exception:
        return ""


_WEATHER_KEYWORDS = [
    # 한국어 — "비"/"눈" 단독 제외 (비빔밥·비자·눈치 등 오탐 방지), 구체적 패턴으로 대체
    "날씨", "기온", "온도", "우산", "더워", "추워", "습도", "예보", "흐려", "맑아", "맑음", "흐림",
    "비 와요", "비가 와", "비 온다", "비 올까", "비 예보", "비올까", "비 왔",
    "눈이 와", "눈 와요", "눈 오나요", "눈 올까", "눈 예보", "눈보라", "눈 왔",
    # English
    "weather", "temperature", "rain", "umbrella", "humid", "forecast", "snow",
    "is it hot", "so hot outside", "too hot today", "is it cold", "so cold outside", "too cold today",
    "hot today", "cold today", "hot outside", "cold outside",
    # 日本語
    "天気", "気温", "雨", "傘", "暑い", "寒い", "湿度", "予報", "雪",
    # 中文
    "天气", "气温", "下雨", "雨伞", "热", "冷", "湿度", "预报", "下雪",
    # ภาษาไทย
    "อากาศ", "อุณหภูมิ", "ฝน", "ร่ม", "ร้อน", "หนาว", "ความชื้น", "พยากรณ์", "หิมะ",
]

_WMO_LABELS: dict[str, dict[int, str]] = {
    "en": {
        0: "☀️ Clear sky", 1: "🌤️ Mainly clear", 2: "⛅ Partly cloudy", 3: "☁️ Overcast",
        45: "🌫️ Foggy", 48: "🌫️ Icy fog",
        51: "🌦️ Light drizzle", 53: "🌦️ Drizzle", 55: "🌧️ Heavy drizzle",
        61: "🌧️ Light rain", 63: "🌧️ Rain", 65: "🌧️ Heavy rain",
        71: "🌨️ Light snow", 73: "❄️ Snow", 75: "❄️ Heavy snow",
        80: "🌦️ Light showers", 81: "🌧️ Showers", 82: "⛈️ Heavy showers",
        95: "⛈️ Thunderstorm", 96: "⛈️ Thunderstorm with hail",
    },
    "ko": {
        0: "☀️ 맑음", 1: "🌤️ 대체로 맑음", 2: "⛅ 구름 조금", 3: "☁️ 흐림",
        45: "🌫️ 안개", 48: "🌫️ 짙은 안개",
        51: "🌦️ 가벼운 이슬비", 53: "🌦️ 이슬비", 55: "🌧️ 강한 이슬비",
        61: "🌧️ 가벼운 비", 63: "🌧️ 비", 65: "🌧️ 강한 비",
        71: "🌨️ 가벼운 눈", 73: "❄️ 눈", 75: "❄️ 폭설",
        80: "🌦️ 소나기", 81: "🌧️ 강한 소나기", 82: "⛈️ 매우 강한 소나기",
        95: "⛈️ 뇌우", 96: "⛈️ 우박 동반 뇌우",
    },
    "ja": {
        0: "☀️ 晴れ", 1: "🌤️ 概ね晴れ", 2: "⛅ 一部曇り", 3: "☁️ 曇り",
        45: "🌫️ 霧", 48: "🌫️ 着氷性の霧",
        51: "🌦️ 小雨", 53: "🌦️ 霧雨", 55: "🌧️ 強い霧雨",
        61: "🌧️ 小雨", 63: "🌧️ 雨", 65: "🌧️ 大雨",
        71: "🌨️ 小雪", 73: "❄️ 雪", 75: "❄️ 大雪",
        80: "🌦️ にわか雨", 81: "🌧️ 強いにわか雨", 82: "⛈️ 激しいにわか雨",
        95: "⛈️ 雷雨", 96: "⛈️ ひょうを伴う雷雨",
    },
    "zh": {
        0: "☀️ 晴天", 1: "🌤️ 大部晴天", 2: "⛅ 局部多云", 3: "☁️ 多云",
        45: "🌫️ 有雾", 48: "🌫️ 冻雾",
        51: "🌦️ 小毛毛雨", 53: "🌦️ 毛毛雨", 55: "🌧️ 大毛毛雨",
        61: "🌧️ 小雨", 63: "🌧️ 中雨", 65: "🌧️ 大雨",
        71: "🌨️ 小雪", 73: "❄️ 中雪", 75: "❄️ 大雪",
        80: "🌦️ 阵雨", 81: "🌧️ 强阵雨", 82: "⛈️ 暴雨",
        95: "⛈️ 雷暴", 96: "⛈️ 冰雹雷暴",
    },
    "th": {
        0: "☀️ ท้องฟ้าแจ่มใส", 1: "🌤️ ส่วนใหญ่แจ่มใส", 2: "⛅ มีเมฆบางส่วน", 3: "☁️ มีเมฆมาก",
        45: "🌫️ มีหมอก", 48: "🌫️ หมอกเยือกแข็ง",
        51: "🌦️ ฝนปรอยเบา", 53: "🌦️ ฝนปรอย", 55: "🌧️ ฝนปรอยหนัก",
        61: "🌧️ ฝนเบา", 63: "🌧️ ฝนปานกลาง", 65: "🌧️ ฝนหนัก",
        71: "🌨️ หิมะเบา", 73: "❄️ หิมะ", 75: "❄️ หิมะหนัก",
        80: "🌦️ ฝนตกเป็นห้วง", 81: "🌧️ ฝนตกหนักเป็นห้วง", 82: "⛈️ ฝนตกหนักมาก",
        95: "⛈️ พายุฝนฟ้าคะนอง", 96: "⛈️ พายุลูกเห็บ",
    },
}

_WEATHER_I18N: dict[str, dict[str, object]] = {
    "en": {
        "title": "**Weather at your location** 🌍",
        "feels": "feels like", "humidity": "Humidity", "wind": "Wind",
        "umbrella": " — ☔ Bring an umbrella!",
        "forecast": "\n**3-Day Forecast**",
        "days": ["Today", "Tomorrow", "Day 3"],
        "no_gps": "📍 Please tap the GPS button to share your location!\nWeather varies across Korea, so I need your exact location 🐯",
    },
    "ko": {
        "title": "**현재 위치 날씨** 🌍",
        "feels": "체감", "humidity": "습도", "wind": "바람",
        "umbrella": " — ☔ 우산 챙기세요!",
        "forecast": "\n**3일 예보**",
        "days": ["오늘", "내일", "모레"],
        "no_gps": "📍 날씨를 알려드리려면 GPS 버튼을 눌러 위치를 공유해 주세요!\n한국은 지역마다 날씨가 달라서 현재 위치가 필요해요 🐯",
    },
    "ja": {
        "title": "**現在地の天気** 🌍",
        "feels": "体感", "humidity": "湿度", "wind": "風速",
        "umbrella": " — ☔ 傘を持ってください！",
        "forecast": "\n**3日間予報**",
        "days": ["今日", "明日", "明後日"],
        "no_gps": "📍 GPSボタンを押して現在地を共有してください！\n韓国は地域によって天気が異なります 🐯",
    },
    "zh": {
        "title": "**当前位置天气** 🌍",
        "feels": "体感", "humidity": "湿度", "wind": "风速",
        "umbrella": " — ☔ 请带雨伞！",
        "forecast": "\n**3天预报**",
        "days": ["今天", "明天", "后天"],
        "no_gps": "📍 请点击GPS按钮分享您的位置！\n韩国各地天气不同 🐯",
    },
    "th": {
        "title": "**สภาพอากาศที่ตำแหน่งของคุณ** 🌍",
        "feels": "รู้สึก", "humidity": "ความชื้น", "wind": "ลม",
        "umbrella": " — ☔ อย่าลืมพกร่ม!",
        "forecast": "\n**พยากรณ์ 3 วัน**",
        "days": ["วันนี้", "พรุ่งนี้", "มะรืน"],
        "no_gps": "📍 กรุณากดปุ่ม GPS เพื่อแชร์ตำแหน่งของคุณ!\nสภาพอากาศในเกาหลีแตกต่างกันตามภูมิภาค 🐯",
    },
}

_OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
_RAINY_CODES = {51, 53, 55, 61, 63, 65, 80, 81, 82, 95, 96}


def _is_weather_query(question: str) -> bool:
    return any(kw in question.lower() for kw in _WEATHER_KEYWORDS)


def _detect_lang(text: str) -> str:
    """5개 지원 언어 감지: ko, ja, zh, th, en"""
    if any('฀' <= c <= '๿' for c in text):
        return "th"
    if any('぀' <= c <= 'ヿ' for c in text):
        return "ja"
    if any('가' <= c <= '힣' for c in text):
        return "ko"
    if any('一' <= c <= '龯' for c in text):
        return "zh"
    return "en"


async def _get_weather(lat: float, lng: float, lang: str = "en") -> str:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                _OPEN_METEO_URL,
                params={
                    "latitude": lat, "longitude": lng,
                    "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code,precipitation",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
                    "timezone": "Asia/Seoul", "forecast_days": 3,
                },
            )
        if resp.status_code != 200:
            return ""
        data = resp.json()
        cur = data.get("current", {})
        daily = data.get("daily", {})

        temp = cur.get("temperature_2m", "?")
        feels = cur.get("apparent_temperature", "?")
        humidity = cur.get("relative_humidity_2m", "?")
        wind = cur.get("wind_speed_10m", "?")
        wmo = cur.get("weather_code", 0)
        precip = cur.get("precipitation", 0) or 0

        i18n = _WEATHER_I18N.get(lang, _WEATHER_I18N["en"])
        wmo_map = _WMO_LABELS.get(lang, _WMO_LABELS["en"])
        cond = wmo_map.get(wmo, "🌡️")
        umbrella = i18n["umbrella"] if precip > 0 or wmo in _RAINY_CODES else ""

        lines = [
            f"{cond}{umbrella}",
            f"🌡️ **{temp}°C** ({i18n['feels']} {feels}°C)",
            f"💧 {i18n['humidity']} {humidity}% · 💨 {i18n['wind']} {wind} km/h",
        ]

        if daily:
            lines.append(i18n["forecast"])
            max_t = daily.get("temperature_2m_max", [])
            min_t = daily.get("temperature_2m_min", [])
            wcodes = daily.get("weather_code", [])
            psum = daily.get("precipitation_sum", [])
            for i in range(min(3, len(max_t))):
                icon = wmo_map.get(wcodes[i], "🌡️").split()[0]
                rain = " ☔" if (psum[i] or 0) > 0.5 else ""
                lines.append(f"{i18n['days'][i]}: {icon} {min_t[i]}°~{max_t[i]}°C{rain}")

        return "\n".join(lines)
    except Exception:
        return ""


async def _is_high_risk(question: str) -> bool:
    """고위험 키워드가 포함된 질문인지 판별.

    도메인별로 키워드를 추가하여 사용한다.
    """
    high_risk_keywords = [
        "소송", "고소", "법적", "손해배상", "위법",
        "개인정보", "유출", "비밀번호", "보안",
    ]
    return any(kw in question for kw in high_risk_keywords)


# ─── 택시 요금 계산 ───────────────────────────────────────────────────────────

_TAXI_KEYWORDS = [
    "택시비", "택시 요금", "택시",
    "taxi fare", "taxi", "cab fare", "cab",
    "タクシー代", "タクシー料金", "タクシー",
    "出租车费", "打车费", "出租车", "打车", "计程车",
    "ค่าแท็กซี่", "แท็กซี่",
]
_TAXI_COST_KEYWORDS = [
    "요금", "얼마", "fare", "cost", "how much", "料金", "いくら", "费用", "多少", "ค่า",
]
_TAXI_DEST_MARKERS = ["까지", "to ", "まで", "到", "去", "ไป"]

_TAXI_I18N: dict[str, dict] = {
    "en": {
        "title": "🚕 Taxi Fare Estimate",
        "to": "Destination", "distance": "Distance", "duration": "Est. time", "min": " min",
        "fare": "Estimated fare",
        "note": "Based on Seoul standard rates (2026). Actual fare may vary by city/region.",
        "night": "🌙 Night surcharge (23:00–04:00) included",
        "tip": "💡 Use **Kakao T** or **UT** app to call a taxi!",
        "no_dest": "📍 Where are you going? (e.g. 'taxi to Gangnam')",
        "no_gps": "📍 Please tap the GPS button!\nI'll calculate the fare from your current location 🐯",
    },
    "ko": {
        "title": "🚕 택시 요금 안내",
        "to": "목적지", "distance": "거리", "duration": "예상 시간", "min": "분",
        "fare": "예상 요금",
        "note": "서울 표준 요금 기준 (2026). 지역마다 다를 수 있어요.",
        "night": "🌙 야간 할증(23:00~04:00) 포함",
        "tip": "💡 **카카오T** 또는 **UT** 앱으로 택시를 부르세요!",
        "no_dest": "📍 어디로 가시나요? (예: '강남까지 택시비')",
        "no_gps": "📍 GPS 버튼을 눌러주세요!\n현재 위치에서 요금을 계산할게요 🐯",
    },
    "ja": {
        "title": "🚕 タクシー料金の目安",
        "to": "目的地", "distance": "距離", "duration": "所要時間", "min": "分",
        "fare": "料金目安",
        "note": "ソウル標準料金基準 (2026)。地域により異なる場合があります。",
        "night": "🌙 深夜割増(23:00〜04:00)込み",
        "tip": "💡 **Kakao T** または **UT** アプリでタクシーを呼べます！",
        "no_dest": "📍 どこへ行きますか？(例：「江南までタクシー代」)",
        "no_gps": "📍 GPSボタンを押してください！\n現在地から料金を計算します 🐯",
    },
    "zh": {
        "title": "🚕 打车费用估算",
        "to": "目的地", "distance": "距离", "duration": "预计时间", "min": "分钟",
        "fare": "预计费用",
        "note": "基于首尔标准费率 (2026)，实际费用因地区而异。",
        "night": "🌙 深夜加价(23:00~04:00)已计入",
        "tip": "💡 使用 **Kakao T** 或 **UT** 应用叫出租车！",
        "no_dest": "📍 您要去哪里？(例如：「打车去江南」)",
        "no_gps": "📍 请点击GPS按钮！\n我将从您的当前位置计算费用 🐯",
    },
    "th": {
        "title": "🚕 ค่าแท็กซี่โดยประมาณ",
        "to": "ปลายทาง", "distance": "ระยะทาง", "duration": "เวลาโดยประมาณ", "min": "นาที",
        "fare": "ค่าโดยสารโดยประมาณ",
        "note": "อ้างอิงอัตราค่าโดยสารมาตรฐานโซล (2026) อาจแตกต่างตามพื้นที่",
        "night": "🌙 ค่าบริการกลางคืน (23:00–04:00) รวมแล้ว",
        "tip": "💡 ใช้แอป **Kakao T** หรือ **UT** เรียกแท็กซี่ได้เลย!",
        "no_dest": "📍 คุณต้องการไปที่ไหน? (เช่น 'แท็กซี่ไปกังนัม')",
        "no_gps": "📍 กรุณากดปุ่ม GPS!\nฉันจะคำนวณค่าโดยสารจากตำแหน่งปัจจุบันของคุณ 🐯",
    },
}

_OSRM_URL = "http://router.project-osrm.org/route/v1/driving"


def _is_taxi_query(question: str) -> bool:
    """GPS 기반 경로 요금 계산이 필요한 질문만 True.
    일반 가격 문의("택시 얼마예요?", "공항 택시 얼마예요?")는 RAG로 처리한다."""
    q = question.lower()
    has_taxi = any(kw in q for kw in _TAXI_KEYWORDS)
    has_dest = any(d in q for d in _TAXI_DEST_MARKERS)
    if has_taxi and has_dest:
        return True
    return any(c in q for c in _TAXI_COST_KEYWORDS) and has_dest


def _extract_dest_text(question: str) -> str:
    """질문에서 목적지 텍스트 추출."""
    remove_words = sorted([
        "택시비", "택시 요금", "택시", "요금", "얼마나", "얼마야", "얼마예요", "얼마",
        "taxi fare", "taxi", "cab fare", "cab", "fare", "cost", "how much",
        "タクシー代", "タクシー料金", "タクシー", "料金", "いくら",
        "出租车费", "打车费", "出租车", "打车", "计程车", "费用", "多少钱", "多少",
        "ค่าแท็กซี่", "แท็กซี่", "ค่า",
    ], key=len, reverse=True)

    q = question
    for w in remove_words:
        q = q.replace(w, " ")
    q = re.sub(r'[\s]+', ' ', q).strip("? ？。.").strip()

    m = re.search(r'에서\s*(.+?)\s*까지', q)
    if m:
        return m.group(1).strip()
    m = re.search(r'(.+?)\s*까지', q)
    if m:
        return m.group(1).strip()
    m = re.search(r'\bto\s+(.+?)(?:\?|$|\.)', q, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    m = re.search(r'(.+?)まで', q)
    if m:
        return m.group(1).strip()
    m = re.search(r'(?:到|去)(.+?)(?:\?|$)', q)
    if m:
        return m.group(1).strip()
    m = re.search(r'ไป(.+?)(?:\?|$)', q)
    if m:
        return m.group(1).strip()
    return q.strip()


async def _geocode_place(place: str) -> tuple[float, float] | None:
    """Kakao 주소→키워드 순으로 장소명 → (lat, lng) 변환. 지역명은 주소 API가 더 정확."""
    if not _KAKAO_REST_API_KEY or not place.strip():
        return None
    headers = {"Authorization": f"KakaoAK {_KAKAO_REST_API_KEY}"}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # 주소 검색 먼저 (일산→고양시, 송도→인천 등 지역명 정확)
            resp = await client.get(
                _KAKAO_ADDRESS_API_URL,
                params={"query": place, "size": 1},
                headers=headers,
            )
            docs = resp.json().get("documents", [])
            if docs:
                return float(docs[0]["y"]), float(docs[0]["x"])
            # 주소 검색 실패 시 키워드 검색 (경복궁, 홍대 등 랜드마크)
            resp = await client.get(
                _KAKAO_API_URL,
                params={"query": place, "size": 1},
                headers=headers,
            )
            docs = resp.json().get("documents", [])
            if docs:
                return float(docs[0]["y"]), float(docs[0]["x"])
    except Exception:
        pass
    return None


async def _get_route(lat1: float, lng1: float, lat2: float, lng2: float) -> tuple[int, int]:
    """OSRM으로 도로 거리(m)와 소요 시간(초) 반환. 실패 시 직선거리 × 1.35 추정."""
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(
                f"{_OSRM_URL}/{lng1},{lat1};{lng2},{lat2}",
                params={"overview": "false"},
            )
        if resp.status_code == 200:
            routes = resp.json().get("routes", [])
            if routes:
                # OSRM은 교통 없는 이론 최속 기준 → 실제 시내 주행 보정
                return int(routes[0]["distance"]), int(routes[0]["duration"] * 1.8)
    except Exception:
        pass

    # Haversine fallback
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    dφ, dλ = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(dλ / 2) ** 2
    dist = int(6371000 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)) * 1.35)
    return dist, int(dist / (25000 / 3600))


def _calc_taxi_fare(distance_m: int, duration_s: int) -> dict:
    """서울 표준 택시 요금 계산 (2026년 기준)."""
    fare = 4800
    if distance_m > 1600:
        fare += ((distance_m - 1600) // 131) * 100
    hour = datetime.now(_KST).hour
    is_night = hour >= 23 or hour < 4
    if is_night:
        fare = int(fare * 1.2)
    return {
        "fare": fare,
        "dist_km": round(distance_m / 1000, 1),
        "min": max(1, round(duration_s / 60)),
        "night": is_night,
    }


# ─── 대중교통 요금표 ──────────────────────────────────────────────────────────

_TRANSIT_FARE_KEYWORDS = [
    # 한국어
    "지하철 요금", "버스 요금", "교통비", "교통 요금", "지하철 얼마", "버스 얼마", "티머니",
    # English
    "subway fare", "metro fare", "bus fare", "transit fare", "t-money", "tmoney",
    # 日本語
    "地下鉄料金", "バス料金", "電車料金", "地下鉄いくら",
    # 中文
    "地铁多少", "公交多少", "交通费", "地铁费",
    # ภาษาไทย
    "ค่ารถไฟ", "ค่ารถเมล์", "ค่าตั๋ว",
]

_TRANSIT_FARE_TABLE: dict[str, str] = {
    "en": (
        "## 🚇 Seoul Transit Fares (2026)\n\n"
        "**Subway & Bus — T-money card**\n"
        "| Passenger | Fare |\n|---|---|\n"
        "| Adult | ₩1,500 (≤10 km) |\n"
        "| Teen 13–18 | ₩800 |\n"
        "| Child 6–12 | ₩500 |\n"
        "| Cash (adult) | +₩200 extra |\n\n"
        "**Airport Railroad (AREX)**\n"
        "- Incheon Airport ↔ Seoul Station: **₩9,500** (43 min)\n"
        "- Direct non-stop: **₩11,000**\n\n"
        "**Airport Bus**: ₩15,000–18,000\n\n"
        "💳 T-money card: GS25, CU, 7-Eleven (₩2,500 deposit)\n"
        "🔄 Transfer discount: free within 30 min (subway ↔ bus)\n"
        "_* Check the Seoul Metro app for the latest fares_"
    ),
    "ko": (
        "## 🚇 서울 대중교통 요금 (2026)\n\n"
        "**지하철·버스 (교통카드 기준)**\n"
        "| | 요금 |\n|---|---|\n"
        "| 성인 | ₩1,500 (10km 이내) |\n"
        "| 청소년 (13~18세) | ₩800 |\n"
        "| 어린이 (6~12세) | ₩500 |\n"
        "| 현금 (성인) | +₩200 추가 |\n\n"
        "**공항철도 (AREX)**\n"
        "- 인천공항 ↔ 서울역: **₩9,500** (43분)\n"
        "- 직통 (무정차): **₩11,000**\n\n"
        "**공항버스**: ₩15,000~18,000\n\n"
        "💳 T-머니: GS25, CU, 세븐일레븐 구매 (카드 보증금 ₩2,500)\n"
        "🔄 환승 할인: 30분 내 지하철↔버스 환승 시 추가 요금 없음\n"
        "_* 최신 요금은 서울 지하철 앱에서 확인하세요_"
    ),
    "ja": (
        "## 🚇 ソウル交通料金 (2026)\n\n"
        "**地下鉄・バス (T-moneyカード)**\n"
        "| | 料金 |\n|---|---|\n"
        "| 大人 | ₩1,500 (10km以内) |\n"
        "| 青少年 13–18歳 | ₩800 |\n"
        "| 子供 6–12歳 | ₩500 |\n"
        "| 現金 (大人) | +₩200 |\n\n"
        "**空港鉄道 (AREX)**\n"
        "- 仁川空港 ↔ ソウル駅: **₩9,500** (43分)\n"
        "- 直通(ノンストップ): **₩11,000**\n\n"
        "**空港バス**: ₩15,000–18,000\n\n"
        "💳 T-moneyカード: GS25, CU, セブンイレブン (デポジット₩2,500)\n"
        "🔄 乗り継ぎ割引: 30分以内の乗り継ぎで割引\n"
        "_* 最新料金はSeoul Metroアプリで確認_"
    ),
    "zh": (
        "## 🚇 首尔交通费用 (2026)\n\n"
        "**地铁·公交 (交通卡)**\n"
        "| | 费用 |\n|---|---|\n"
        "| 成人 | ₩1,500 (10公里内) |\n"
        "| 青少年 13–18岁 | ₩800 |\n"
        "| 儿童 6–12岁 | ₩500 |\n"
        "| 现金 (成人) | +₩200 |\n\n"
        "**机场铁路 (AREX)**\n"
        "- 仁川机场 ↔ 首尔站: **₩9,500** (43分钟)\n"
        "- 直达 (无停靠): **₩11,000**\n\n"
        "**机场巴士**: ₩15,000–18,000\n\n"
        "💳 T-money卡: GS25, CU, 7-Eleven (押金₩2,500)\n"
        "🔄 换乘优惠: 30分钟内换乘地铁↔公交享折扣\n"
        "_* 最新费用请在Seoul Metro应用中查看_"
    ),
    "th": (
        "## 🚇 ค่าโดยสารโซล (2026)\n\n"
        "**รถไฟฟ้า·รถบัส (บัตร T-money)**\n"
        "| | ค่าโดยสาร |\n|---|---|\n"
        "| ผู้ใหญ่ | ₩1,500 (ไม่เกิน 10 กม.) |\n"
        "| วัยรุ่น 13–18 ปี | ₩800 |\n"
        "| เด็ก 6–12 ปี | ₩500 |\n"
        "| เงินสด (ผู้ใหญ่) | +₩200 |\n\n"
        "**รถไฟสนามบิน (AREX)**\n"
        "- สนามบินอินชอน ↔ สถานีโซล: **₩9,500** (43 นาที)\n"
        "- ตรงถึง (ไม่จอดระหว่างทาง): **₩11,000**\n\n"
        "**รถบัสสนามบิน**: ₩15,000–18,000\n\n"
        "💳 บัตร T-money: GS25, CU, 7-Eleven (มัดจำ₩2,500)\n"
        "🔄 ส่วนลดต่อรถ: ต่อรถภายใน 30 นาที ไม่เสียค่าเพิ่ม\n"
        "_* ตรวจสอบค่าโดยสารล่าสุดในแอป Seoul Metro_"
    ),
}


def _is_transit_fare_query(question: str) -> bool:
    q = question.lower()
    return any(kw in q for kw in _TRANSIT_FARE_KEYWORDS)


# ─── 대중교통 길찾기 ──────────────────────────────────────────────────────────

_NAV_KEYWORDS = [
    # 한국어
    "어떻게 가요", "어떻게 가", "어떻게 갈", "가는 법", "가는 방법", "가려면",
    "대중교통으로", "지하철로 가", "길찾기",
    # English
    "how to get to", "how do i get", "directions to", "transit to",
    "take the subway to", "take the bus to",
    # 日本語
    "行き方", "どうやって行", "電車で行",
    # 中文
    "怎么去", "如何去", "坐地铁",
    # ภาษาไทย
    "ไปยังไง", "เดินทางไป", "วิธีไป",
]

_NAV_I18N: dict[str, dict] = {
    "en": {
        "title": "🗺️ Getting to",
        "summary": "Tap a button to open transit directions",
        "google": "Google Maps",
        "naver": "Naver Maps",
        "tip": "Naver Maps is more accurate for Korean transit 🇰🇷",
        "no_dest": "📍 Where do you want to go? (e.g. 'how to get to Gyeongbokgung')",
    },
    "ko": {
        "title": "🗺️",
        "summary": "버튼을 눌러 지도 앱으로 바로 열어보세요",
        "google": "구글 지도",
        "naver": "네이버 지도",
        "tip": "한국에서는 네이버 지도가 더 정확해요 🇰🇷",
        "no_dest": "📍 어디로 가시나요? (예: '경복궁 어떻게 가요')",
    },
    "ja": {
        "title": "🗺️",
        "summary": "ボタンをタップしてマップを開いてください",
        "google": "Google マップ",
        "naver": "Naver マップ",
        "tip": "韓国では Naver マップがより正確です 🇰🇷",
        "no_dest": "📍 どこへ行きますか？(例：「景福宮の行き方」)",
    },
    "zh": {
        "title": "🗺️ 前往",
        "summary": "点击按钮在地图中查看路线",
        "google": "谷歌地图",
        "naver": "Naver地图",
        "tip": "在韩国，Naver地图更准确 🇰🇷",
        "no_dest": "📍 您要去哪里？(例如：「怎么去景福宫」)",
    },
    "th": {
        "title": "🗺️ เดินทางไป",
        "summary": "กดปุ่มเพื่อเปิดแผนที่และดูเส้นทาง",
        "google": "Google Maps",
        "naver": "Naver Maps",
        "tip": "Naver Maps แม่นยำกว่าสำหรับระบบขนส่งเกาหลี 🇰🇷",
        "no_dest": "📍 คุณต้องการไปที่ไหน? (เช่น 'วิธีไปคยองบกกุง')",
    },
}


def _is_navigation_query(question: str) -> bool:
    q = question.lower()
    return any(kw in q for kw in _NAV_KEYWORDS)


def _extract_nav_dest(question: str) -> str:
    """길찾기 질문에서 목적지 추출."""
    remove_nav = sorted([
        "어떻게 가요", "어떻게 가", "어떻게 갈", "가는 법", "가는 방법", "가려면",
        "대중교통으로", "지하철로 가", "버스로 가", "길찾기",
        "how to get to", "how do i get to", "how to go to", "directions to",
        "transit to", "take the subway to", "take the bus to",
        "行き方", "どうやって行く", "電車で行く",
        "怎么去", "如何去", "坐地铁去",
        "ไปยังไง", "เดินทางไป", "วิธีไป",
    ], key=len, reverse=True)
    q = question
    for w in remove_nav:
        q = q.replace(w, " ")
    return re.sub(r'[\s]+', ' ', q).strip("? ？。.까지에서").strip()


async def _build_nav_response(question: str, lat: float | None, lng: float | None, lang: str) -> str:
    from urllib.parse import quote
    dest_text = _extract_nav_dest(question)
    if not dest_text:
        return _NAV_I18N.get(lang, _NAV_I18N["en"])["no_dest"]

    dest_coords = await _geocode_place(dest_text)
    i18n = _NAV_I18N.get(lang, _NAV_I18N["en"])

    if lat is not None and lng is not None and dest_coords:
        gmaps = (
            f"https://www.google.com/maps/dir/?api=1"
            f"&origin={lat},{lng}"
            f"&destination={dest_coords[0]},{dest_coords[1]}"
            f"&travelmode=transit"
        )
    elif dest_coords:
        gmaps = (
            f"https://www.google.com/maps/dir/?api=1"
            f"&destination={dest_coords[0]},{dest_coords[1]}"
            f"&travelmode=transit"
        )
    else:
        gmaps = f"https://www.google.com/maps/dir/?api=1&destination={quote(dest_text)}&travelmode=transit"

    naver = f"https://map.naver.com/v5/search/{quote(dest_text)}"

    return (
        f"**{i18n['title']} {dest_text}**\n"
        f"_{i18n['summary']}_\n\n"
        f"[{i18n['google']}]({gmaps})  [{i18n['naver']}]({naver})\n\n"
        f"_{i18n['tip']}_"
    )


def _format_taxi_result(dest_name: str, r: dict, lang: str) -> str:
    i = _TAXI_I18N.get(lang, _TAXI_I18N["en"])
    night_line = f"\n_{i['night']}_" if r["night"] else ""
    return (
        f"## {i['title']}\n\n"
        f"🏁 **{i['to']}**: {dest_name}\n"
        f"📏 **{i['distance']}**: {r['dist_km']} km\n"
        f"⏱️ **{i['duration']}**: ~{r['min']}{i['min']}\n"
        f"💰 **{i['fare']}**: ₩{r['fare']:,}{night_line}\n\n"
        f"_{i['note']}_\n\n"
        f"{i['tip']}"
    )
