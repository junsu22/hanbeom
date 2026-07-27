"""메인 RAG 체인: Intent 분류 → 검색 → 생성 → 품질 검증 통합. v2"""

from collections.abc import AsyncGenerator

import os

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


async def run_rag(
    question: str,
    company_code: str,
    conversation_history: list[dict] | None = None,
    location_context: str = "",
    lat: float | None = None,
    lng: float | None = None,
) -> dict:
    """RAG 파이프라인 실행 (동기 응답)."""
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
        search_q = question
        if conversation_history:
            search_q = await rewrite_with_context(question, conversation_history)
        kakao_query = _clean_kakao_query(search_q, strip_location_modifiers=True)
        kakao_results = await _search_kakao_places(kakao_query, lat=lat, lng=lng)
        if kakao_results:
            header = f"**{kakao_query}** 검색 결과예요! 🗺️\n\n"
            return {
                "answer": header + kakao_results,
                "sources": [{"content": kakao_results[:200], "source": "kakao_local_api"}],
                "intent": "rag",
            }

    working_q = f"[User context: {location_context}]\n\n{question}" if location_context else question
    intent, clarifying_question = await classify_intent(working_q)

    if intent == "clarifying" and clarifying_question:
        return {"answer": clarifying_question, "sources": [], "intent": intent}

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

    # 장소 검색 쿼리 → 카카오 API 직접 반환 (LLM URL 드랍 우회)
    if _is_location_query(question):
        kakao_query = _clean_kakao_query(search_query)
        kakao_results = await _search_kakao_places(kakao_query, lat=lat, lng=lng)
        if kakao_results:
            header = f"**{kakao_query}** 검색 결과예요! 🗺️\n\n"
            answer = header + kakao_results
            return {"answer": answer, "sources": [{"content": kakao_results[:200], "source": "kakao_local_api"}], "intent": intent}

    documents = await hybrid_search(search_query, company_code)

    if not documents:
        return {"answer": get_msg("no_result", question), "sources": [], "intent": intent}

    # Self-Verifier: 문서 관련성 판정
    is_relevant = await self_verify(question, documents)
    if not is_relevant:
        return {"answer": get_msg("no_result", question), "sources": [], "intent": intent}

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
        search_q = question
        if conversation_history:
            search_q = await rewrite_with_context(question, conversation_history)
        kakao_query = _clean_kakao_query(search_q, strip_location_modifiers=True)
        kakao_results = await _search_kakao_places(kakao_query, lat=lat, lng=lng)
        if kakao_results:
            yield f"**{kakao_query}** 검색 결과예요! 🗺️\n\n" + kakao_results
            return

    working_q = f"[User context: {location_context}]\n\n{question}" if location_context else question
    intent, clarifying_question = await classify_intent(working_q)

    if intent == "clarifying" and clarifying_question:
        yield clarifying_question
        return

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

    if not documents:
        yield get_msg("no_result", question)
        return

    # Self-Verifier
    is_relevant = await self_verify(question, documents)
    if not is_relevant:
        yield get_msg("no_result", question)
        return

    # Self-Verifier 통과 후 카카오 실시간 장소 결과 주입
    if _is_location_query(question):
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
    "맛집", "식당", "카페", "음식점", "술집", "근처", "추천", "어디",
    "먹을", "갈 곳", "restaurant", "cafe", "nearby", "where to eat",
]

_KAKAO_API_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
_KAKAO_REST_API_KEY = os.getenv("KAKAO_REST_API_KEY", "")

_REQUEST_VERBS = ["알려줘", "알려주세요", "추천해줘", "추천해주세요", "찾아줘", "찾아주세요", "어디야", "어디 있어", "있어?", "있나요", "알려줄래"]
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


def _is_location_query(question: str) -> bool:
    return any(kw in question for kw in _LOCATION_KEYWORDS)


_KAKAO_CATEGORY_API_URL = "https://dapi.kakao.com/v2/local/search/category.json"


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
        lines = []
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
        return "\n".join(lines)
    except Exception:
        return ""


_WEATHER_KEYWORDS = [
    # 한국어
    "날씨", "기온", "온도", "비", "우산", "더워", "추워", "습도", "예보", "흐려", "맑아", "눈", "맑음", "흐림",
    # English
    "weather", "temperature", "rain", "umbrella", "hot", "cold", "humid", "forecast", "snow",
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
