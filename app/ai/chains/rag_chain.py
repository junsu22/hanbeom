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
    _extract_region,
    _extract_location_prefix,
    _strip_leading_location_prefix,
    _is_kakao_region,
    _clean_kakao_query,
    _geocode_place,
    _kakao_lookup_place,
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
    build_nav_links_block,
    is_intl_flight_query,
    _INTL_FLIGHT_RESPONSE,
)
from app.ai.chains.tavily_service import is_trend_question, search_tavily
from app.ai.chains.verifier import self_verify, llm_judge
from app.ai.chains.holiday_handler import _is_holiday_date_query, get_holiday_answer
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

# 실시간 검색·ChromaDB 둘 다 근거 문서를 못 찾았을 때 LLM이 특정 업체의 메뉴·영업시간·
# 업종 등을 지어내는 것을 막기 위한 안전장치 (예: 존재하지 않는 정보로 업체 프로필 날조)
_NO_GROUNDING_NOTE = (
    "\n\n[System note: No matching information was found in real-time web search or the "
    "knowledge base for this question. Do NOT invent specific facts (menu items, prices, "
    "opening hours, business category/type, etc.). If you don't have verified information, "
    "say so honestly and suggest checking Kakao Map or Naver Map directly.]"
)
# 위치·업체 검색 신호가 전혀 없는 질문(예: 낯선 고유명사·제목을 맥락 없이 그냥 입력)에도
# 위 노트가 "카카오맵/네이버맵 확인" 문구를 달고 나가면 LLM이 이걸 장소/업체 질문으로
# 오해하고 "이게 장소 이름이에요?" 식으로 되묻는 문제가 있었다(2026-08-30, "선재업고튀어"만
# 입력했을 때 재현). 장소 검색 신호(_is_location_query)가 없으면 지도 안내 없이 그냥
# 모른다고 솔직히 말하도록 유도한다.
_NO_GROUNDING_NOTE_GENERIC = (
    "\n\n[System note: No matching information was found in real-time web search or the "
    "knowledge base for this question. Do NOT invent specific facts. If you don't recognize "
    "this term or don't have verified information about it, say so honestly. Do NOT assume "
    "it refers to a place, business, or location, and do NOT suggest checking Kakao Map or "
    "Naver Map — nothing in the question indicates a location search.]"
)

_TAVILY_PREFIX = {
    "en": "Web search results (use this to answer; respond ENTIRELY in English):\n\n",
    "ja": "ウェブ検索結果（日本語のみで回答してください）：\n\n",
    "zh": "网络搜索结果（请完全用中文回答）：\n\n",
    "th": "ผลการค้นหาเว็บ (กรุณาตอบเป็นภาษาไทยทั้งหมด):\n\n",
    "vi": "Kết quả tìm kiếm web (hãy trả lời hoàn toàn bằng tiếng Việt):\n\n",
    "ko": "[실시간 웹 검색 참고자료 — 구체적인 정보가 있으면 자신 있게 안내한다. 단, 시스템에 고정된 팩트(영업시간·요금 등)가 있으면 검색 결과보다 시스템 팩트를 반드시 우선 적용한다.]\n\n",
}


_ENTITY_DETAIL_KW = [
    "메뉴", "영업시간", "몇시", "몇 시", "문 열", "문 닫", "뭐 팔", "뭐팔",
    "어떤 곳", "어떤곳", "무슨 곳", "위치가", "주소가", "전화번호",
    "가격이", "얼마예요", "얼마에요", "얼마야", "리뷰", "맛있어", "유명해", "뭐하는",
]


def _looks_like_entity_query(search_query: str, candidate: str, extra_loc_prefix: str | None = None) -> bool:
    """카카오 실체 확인을 시도할 만큼 '특정 업체 상세 질문'다운지 판별.

    _extract_nearby_place는 원래 "근처 X" 맥락 전용으로 만들어진 함수라 게이트 없이
    쓰면 "신용카드 어떻게 만들어?" 같은 일반 질문의 명사까지 업체명으로 오인해
    엉뚱한 카카오 검색 결과를 근거로 주입할 위험이 있다 — 업체 상세를 묻는 질문
    (메뉴·영업시간·가격 등 키워드가 있거나, 업체명만 달랑 온 경우)일 때만 허용한다.

    extra_loc_prefix: _extract_location_prefix가 정적 목록/접미사 패턴으로 못 잡는
    지명("강남" 등)을 _kakao_entity_check가 카카오 주소 API로 동적으로 확인한 경우
    전달받아 잔여 길이 계산에서 같이 제외한다.
    """
    q = search_query.strip()
    if any(kw in q for kw in _ENTITY_DETAIL_KW):
        return True
    residual = q.replace(candidate, "").strip(" ?.!,")
    # 지역명("대전에는")·구/동/역 수식어("서초구")·조사·존재 여부를 묻는 어미("있어?")는
    # 실제 질문 내용이 아니므로 잔여 길이 계산에서 제외한다 (안 그러면 "서초구 미분당
    # 있어?" 같은 질문이 게이트를 통과 못 함).
    loc_prefix = _extract_location_prefix(q) or extra_loc_prefix
    if loc_prefix:
        residual = residual.replace(loc_prefix, "")
    for particle in ("에는", "에서", "은", "는", "이", "가", "도", "의", "에",
                     "있어요", "있나요", "있습니까", "있나", "있어"):
        residual = residual.replace(particle, "")
    residual = residual.strip()
    # "나락이 뭐야?"류는 업체 조회가 아니라 단어 뜻을 묻는 질문인데, 후보명·조사를
    # 제거하고 남는 게 "뭐야"류 표현뿐이면 짧다는 이유로 업체 상세 질문으로 오인해
    # "나락서점" 같은 부분일치 업체 정보를 엉뚱하게 답하던 문제 (2026-09-04 발견).
    # "what is galbi?"가 위치검색으로 새던 것과 같은 근본 원인(한국어 "뭐야"류 의문
    # 표현이 정보성 질문 판별 목록에서 누락)의 다른 인스턴스.
    if residual in ("뭐야", "뭐예요", "뭐죠", "뭔가요", "뭔지", "무엇인가요", "무엇이에요", "무엇이야"):
        return False
    return len(residual) <= 4


async def _kakao_entity_check(search_query: str) -> tuple[Document | None, bool, bool]:
    """특정 업체명 질문일 때 카카오 실제 DB로 사실 확인 (Tavily/ChromaDB 둘 다 실패했을 때만 호출).

    프롬프트로 "지어내지 마라"고 부탁하는 것보다, 애초에 틀린 업종·상호를 만들
    재료 자체를 주지 않는 게 근본적인 방지책 — 카카오는 실제 사업자 등록 DB라
    Tavily 웹검색이나 LLM 자체 지식보다 신뢰도가 높다.

    반환: (grounding용 Document 또는 None, 업체명 후보가 있었는지 여부,
    지역까지 특정했는데 카카오에 전혀 없었는지 여부).
    후보는 있었는데 카카오에도 없으면 그 이름의 업체가 존재하지 않거나 폐업했을
    가능성이 높다는 강한 신호 — 호출부에서 no_result로 처리한다.
    특히 지역명까지 명시된 질문(예: "서울에는 미분당이 있어?")에서 카카오가 0건이면,
    Tavily로 넘어가면 일반적인 브랜드 정보를 그 지역 매장이 실재하는 것처럼 지어내는
    할루시네이션으로 이어지므로 세 번째 값으로 강하게 알려 Tavily를 건너뛰게 한다.
    """
    if _detect_lang(search_query) != "ko":
        return None, False, False
    candidate = _extract_nearby_place(search_query)
    loc_prefix = _extract_location_prefix(search_query)
    if candidate and loc_prefix and candidate == loc_prefix:
        # "대전에는 미분당이 있어?", "서초구 미분당 있어?"처럼 지역/행정구역 수식어가
        # 문장 맨 앞에 오면 그 수식어 자체를 업체명으로 오인하는 문제 — 수식어를
        # 뗀 나머지에서 다시 추출한다. (시/도뿐 아니라 "~구/~동/~역"까지 일반화)
        alt = _extract_nearby_place(_strip_leading_location_prefix(search_query, loc_prefix))
        if alt:
            candidate = alt

    dynamic_loc_prefix: str | None = None
    if candidate and not loc_prefix:
        # "강남"/"홍대"처럼 시/도 목록에도 없고 구/동/역 접미사도 없는 지명은 위
        # 정적 판별로 못 걸러진다 — 나머지에서 뽑은 대안 후보가 실제로 있을 때만
        # (쓸데없는 API 호출 방지) 카카오 주소 API로 첫 단어가 지명인지 확인한다.
        alt = _extract_nearby_place(_strip_leading_location_prefix(search_query, candidate))
        if alt and await _is_kakao_region(candidate):
            dynamic_loc_prefix = candidate
            candidate = alt

    if not candidate or not _looks_like_entity_query(search_query, candidate, dynamic_loc_prefix):
        return None, False, False
    region_match = _extract_region(search_query)
    region, region_aliases = region_match if region_match else (None, None)
    # 카카오 검색어 보강은 시/도뿐 아니라 구/동/역 수식어·동적으로 확인한 지명도 포함
    # (region_aliases는 시/도일 때만 채워지므로 region_mismatch 검증은 시/도 단위에서만 동작한다).
    effective_region = loc_prefix or dynamic_loc_prefix or region
    place = await _kakao_lookup_place(candidate, region=effective_region, region_aliases=region_aliases)
    if not place:
        return None, True, bool(effective_region)
    content = (
        "[카카오맵 등록 정보 — 실제로 확인된 사실이므로 이 정보와 다른 내용(다른 지역·업종·"
        "상호 등)을 지어내거나 사용자 질문에 맞춰 임의로 바꾸지 않는다. 이 정보에 없는 거리·"
        "이동시간·추천 문구(예: '그리 멀지 않아요', '한 번 가볼 만해요')도 절대 지어내지 않는다 "
        "— 사용자의 실제 현재 위치를 알 수 없으므로 거리·근접성 관련 언급은 하지 않는다]\n"
        f"상호명: {place['name']}\n업종: {place['category']}\n주소: {place['address']}"
    )
    if place["phone"]:
        content += f"\n전화: {place['phone']}"
    if place.get("url"):
        content += f"\n지도 링크: {place['url']}"
        content += (
            "\n\n[사용자가 직접 검색할 필요 없이 바로 지도 앱으로 이동할 수 있도록, "
            "위 지도 링크를 답변에 그대로 포함시켜라]"
        )
    if place.get("region_mismatch") and region:
        content += (
            f"\n\n[참고: 사용자는 '{region}' 지역을 물었지만 이 업체의 실제 주소는 위와 같이 "
            f"다른 지역입니다. 주소를 '{region}'으로 바꿔 말하지 말고 실제 주소 그대로 정직하게 "
            "안내하세요.]"
        )
    return Document(page_content=content, metadata={"source": "kakao_local_api"}), True, False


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


_TRAILING_TYPO_RE = re.compile(r'[?>]*>+\s*$')


def _normalize_trailing_typo(question: str) -> str:
    """"?"(Shift+/)를 치려다 인접 키인 "."을 Shift와 함께 눌러 문장 끝에 ">"가
    붙는 오타가 잦다 — 끝에 ">"가 있으면 "?"로 교정해 질문으로 인식되게 한다."""
    if re.search(r'>\s*$', question):
        return _TRAILING_TYPO_RE.sub("?", question.rstrip())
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
    question = _normalize_trailing_typo(question)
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

    if _is_holiday_date_query(clean_q):
        lang = _detect_lang(clean_q)
        holiday_answer = await get_holiday_answer(clean_q, lang)
        if holiday_answer:
            return {"answer": holiday_answer, "sources": [], "intent": "holiday"}

    if _is_navigation_query(clean_q):
        lang = _detect_lang(clean_q)
        # 목적지에 지하철 노선·출구·버스 번호 등 구체적 문서 정보가 있으면 지도
        # 링크만 주지 않고 RAG로 사실을 답변한 뒤 지도 링크를 덧붙인다 (2026-08-30 확인 —
        # "수원 행궁동 가는 법" 같은 질문이 통째로 지도 링크로만 처리되던 문제).
        # self_verify는 점수 게이트 없이 항상 실행한다 — 일반 RAG 경로와 달리 이
        # 코퍼스의 "교통" 일반 문서(01_transportation.txt 등)가 "~에 어떻게 가요"류
        # 질문과 표면적으로 유사해 0.40 이상 점수를 흔히 받지만, 특정 목적지의 구체적
        # 사실은 담고 있지 않은 경우가 실측 확인됨(2026-08-30). 점수만으로는 "이 문서가
        # 이 목적지에 실제로 답하는가"를 구분 못 해 self_verify의 판정 기준(관련은 있지만
        # 불충분하면 NO)이 반드시 필요하다.
        nav_documents = await hybrid_search(clean_q, company_code)
        if nav_documents and not await self_verify(clean_q, nav_documents):
            nav_documents = []
        if nav_documents:
            nav_answer = await generate_answer(clean_q, nav_documents, company_code, conversation_history)
            links_block = await build_nav_links_block(clean_q, lat, lng, lang)
            if links_block:
                nav_answer = f"{nav_answer}\n\n{links_block}"
            return {
                "answer": nav_answer,
                "sources": [
                    {"content": doc.page_content[:200], "source": doc.metadata.get("source", "")}
                    for doc in nav_documents
                ],
                "intent": "navigation",
            }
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
        answer = await generate_chitchat(question, date_context=location_context, conversation_history=conversation_history)
        return {"answer": answer, "sources": [], "intent": intent}

    if intent in FIXED_RESPONSES:
        return {"answer": get_msg(intent, question), "sources": [], "intent": intent}

    search_query = question
    if conversation_history:
        search_query = await rewrite_with_context(question, conversation_history)

    # 특정 업체명 상세 질문이면 Tavily/ChromaDB보다 먼저 카카오 실제 등록 정보로 확인한다.
    # Tavily는 애매하거나 무관한 웹 결과라도 비어있지만 않으면 그걸로 답변을 만들어버려서
    # (예: "미분당이 뭐야?"에 엉뚱한 웹 스니펫으로 "실존하지 않는 업체"라고 잘못 단정) 이
    # 체크가 Tavily 뒤에 있으면 사실상 발동을 못 함 — 반드시 먼저 확인해야 한다.
    kakao_entity_doc, had_entity_candidate, region_confirmed_absent = await _kakao_entity_check(search_query)
    if kakao_entity_doc:
        answer = await generate_answer(working_q, [kakao_entity_doc], company_code, conversation_history)
        return {
            "answer": answer,
            "sources": [{"content": kakao_entity_doc.page_content[:200], "source": "kakao_local_api"}],
            "intent": intent,
        }
    if region_confirmed_absent:
        # 카카오(실제 사업자 DB)가 지역명까지 넣어 검색해도 0건이면 그 지역엔 없다는
        # 확실한 신호 — Tavily로 넘기면 일반 브랜드 정보를 그 지역 매장 실존처럼
        # 지어내는 할루시네이션(예: "서울 매장" 날조)이 나오므로 여기서 바로 끊는다.
        return {"answer": get_msg("no_result", question), "sources": [], "intent": intent}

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

    if is_trend_question(search_query):
        print(f"[RAG] Tavily trend-gate 통과 — query={search_query[:60]}", flush=True)
        tavily_context = await search_tavily(search_query)
        if tavily_context:
            lang = _detect_lang(question)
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
        # 0.30~0.35=완전 무관, 0.45~0.65=정상 매칭(니치 질문 포함), 0.66+=확실한 매칭으로
        # 실측 확인(2026-08-30). 기존 0.75는 사실상 항상 게이트가 걸려 정상 매칭까지
        # self_verify(2회 YES/NO 판정)로 넘기고, 이 작은 판정 LLM이 관련 문서가 있어도
        # NO를 내는 오탐이 잦아 K-POP 등 니치 질문에서 정상 컨텍스트가 통째로 삭제됐다.
        if top_score < 0.40:
            is_relevant = await self_verify(question, documents)
            if not is_relevant:
                documents = []

    if not documents:
        if had_entity_candidate:
            return {"answer": get_msg("no_result", question), "sources": [], "intent": intent}
        if _is_location_query(question):
            working_q += _NO_GROUNDING_NOTE
        else:
            # 로컬 지식베이스에 전혀 없는 신조어·최신 용어일 수 있으므로, 포기하고 "모르겠다"
            # 고 답하기 전에 마지막으로 한 번 실시간 웹 검색을 시도한다 (2026-09-05, "야르가
            # 뭐야?" 같은 질문이 is_trend_question의 고정 키워드 목록에 없어 웹검색 기회조차
            # 못 얻고 바로 되묻기만 하던 문제). 위치질의는 지역-존재 날조 위험이 있어(위 주석
            # 참고) 이 폴백에서 제외하고 기존 _NO_GROUNDING_NOTE 경로를 그대로 둔다.
            tavily_context = await search_tavily(search_query)
            if tavily_context:
                lang = _detect_lang(question)
                web_prefix = _TAVILY_PREFIX.get(lang, _TAVILY_PREFIX["ko"])
                tavily_doc = Document(
                    page_content=f"{web_prefix}{tavily_context}", metadata={"source": "tavily_web"}
                )
                answer = await generate_answer(working_q, [tavily_doc], company_code, conversation_history)
                return {
                    "answer": answer,
                    "sources": [{"content": tavily_context[:200], "source": "tavily_web"}],
                    "intent": "trend",
                }
            working_q += _NO_GROUNDING_NOTE_GENERIC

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
    question = _normalize_trailing_typo(question)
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

    if _is_holiday_date_query(clean_q):
        lang = _detect_lang(clean_q)
        holiday_answer = await get_holiday_answer(clean_q, lang)
        if holiday_answer:
            yield holiday_answer
            return

    if _is_navigation_query(clean_q):
        lang = _detect_lang(clean_q)
        nav_documents = await hybrid_search(clean_q, company_code)
        if nav_documents and not await self_verify(clean_q, nav_documents):
            nav_documents = []
        if nav_documents:
            async for chunk in generate_answer_stream(clean_q, nav_documents, company_code, conversation_history):
                yield chunk
            links_block = await build_nav_links_block(clean_q, lat, lng, lang)
            if links_block:
                yield f"\n\n{links_block}"
            yield {"__intent__": "navigation"}
            return
        yield await _build_nav_response(clean_q, lat, lng, lang)
        yield {"__intent__": "navigation"}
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
        answer = await generate_chitchat(question, date_context=location_context, conversation_history=conversation_history)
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

    # 특정 업체명 상세 질문이면 Tavily/ChromaDB보다 먼저 카카오 실제 등록 정보로 확인한다
    # (이유는 run_rag의 동일 주석 참고 — Tavily가 먼저면 애매한 웹 결과로 잘못 단정해버림)
    kakao_entity_doc, had_entity_candidate, region_confirmed_absent = await _kakao_entity_check(search_query)
    if kakao_entity_doc:
        async for chunk in generate_answer_stream(working_q, [kakao_entity_doc], company_code, conversation_history):
            yield chunk
        yield {"__intent__": intent}
        return
    if region_confirmed_absent:
        # run_rag의 동일 분기 참고 — 카카오가 지역명까지 넣어도 0건이면 그 지역엔
        # 없다는 확실한 신호이므로 Tavily의 지역-존재 날조를 막기 위해 바로 끊는다.
        yield get_msg("no_result", question)
        yield {"__intent__": intent}
        return

    if is_trend_question(search_query):
        print(f"[RAG stream] Tavily trend-gate 통과 — query={search_query[:60]}", flush=True)
        tavily_context = await search_tavily(search_query)
        if tavily_context:
            lang = _detect_lang(question)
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
        if top_score < 0.40:
            is_relevant = await self_verify(question, documents)
            if not is_relevant:
                documents = []

    if not documents:
        if had_entity_candidate:
            yield get_msg("no_result", question)
            yield {"__intent__": intent}
            return
        if _is_location_query(question):
            working_q += _NO_GROUNDING_NOTE
        else:
            # run_rag의 동일 분기 참고 — 로컬 지식베이스에 전혀 없는 신조어일 수 있으니
            # 되묻기 전에 마지막으로 한 번 실시간 웹 검색을 시도한다 (2026-09-05).
            tavily_context = await search_tavily(search_query)
            if tavily_context:
                lang = _detect_lang(question)
                web_prefix = _TAVILY_PREFIX.get(lang, _TAVILY_PREFIX["ko"])
                tavily_doc = Document(
                    page_content=f"{web_prefix}{tavily_context}", metadata={"source": "tavily_web"}
                )
                async for chunk in generate_answer_stream(working_q, [tavily_doc], company_code, conversation_history):
                    yield chunk
                yield {"__intent__": "trend"}
                return
            working_q += _NO_GROUNDING_NOTE_GENERIC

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
