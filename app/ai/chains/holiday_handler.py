"""공휴일/명절 날짜 쿼리 처리 — 공공데이터포털(한국천문연구원) 특일 정보 API.

음력 기반 명절(설날·추석)은 매년 날짜가 바뀌고 대체공휴일 규정도 있어 LLM 자체
지식만으로는 틀린 연도의 날짜를 "그럴듯하게" 답할 위험이 크다. 실제 여행 일정에
영향을 주는 정보라 드라마 줄거리 같은 저위험 잡담과 달리 정확한 근거가 필요해,
공식 API로 조회한 값만 사용한다.
"""

import os
import re
from datetime import date, datetime

import httpx

_HOLIDAY_API_KEY = os.getenv("HOLIDAY_API_KEY", "")
_HOLIDAY_API_URL = "https://apis.data.go.kr/B090041/openapi/service/SpcdeInfoService/getRestDeInfo"

# 캐노니컬 키 → (API dateName에 매칭시킬 부분 문자열, 질문에서 인식할 키워드들)
_HOLIDAY_MAP: dict[str, tuple[str, list[str]]] = {
    "신정": ("1월1일", ["신정", "1월1일", "new year's day", "new years day"]),
    "설날": ("설날", ["설날", "구정", "seollal", "lunar new year", "korean new year"]),
    "삼일절": ("삼일절", ["삼일절", "3.1절", "3·1절", "march 1", "independence movement day"]),
    "노동절": ("노동절", ["노동절", "근로자의날", "근로자의 날", "labor day"]),
    "어린이날": ("어린이날", ["어린이날", "children's day", "childrens day"]),
    "부처님오신날": ("부처님오신날", ["부처님오신날", "석가탄신일", "buddha's birthday"]),
    "현충일": ("현충일", ["현충일", "memorial day"]),
    "제헌절": ("제헌절", ["제헌절", "constitution day"]),
    "광복절": ("광복절", ["광복절", "liberation day"]),
    "추석": ("추석", ["추석", "한가위", "chuseok"]),
    "개천절": ("개천절", ["개천절", "national foundation day"]),
    "한글날": ("한글날", ["한글날", "hangul day"]),
    "성탄절": ("기독탄신일", ["성탄절", "크리스마스", "christmas"]),
}

_HOLIDAY_DISPLAY_NAME: dict[str, dict[str, str]] = {
    "신정": {"ko": "신정", "en": "New Year's Day", "ja": "元日", "zh": "元旦", "th": "วันปีใหม่"},
    "설날": {"ko": "설날", "en": "Seollal (Lunar New Year)", "ja": "ソルラル（旧正月）", "zh": "春节", "th": "ซอลลัล (ปีใหม่จันทรคติ)"},
    "삼일절": {"ko": "삼일절", "en": "Independence Movement Day (Mar 1)", "ja": "三一節", "zh": "三一节", "th": "วันขบวนการเอกราช"},
    "노동절": {"ko": "노동절", "en": "Labor Day", "ja": "労働節", "zh": "劳动节", "th": "วันแรงงาน"},
    "어린이날": {"ko": "어린이날", "en": "Children's Day", "ja": "こどもの日", "zh": "儿童节", "th": "วันเด็ก"},
    "부처님오신날": {"ko": "부처님오신날", "en": "Buddha's Birthday", "ja": "釈迦誕生日", "zh": "佛诞节", "th": "วันวิสาขบูชา"},
    "현충일": {"ko": "현충일", "en": "Memorial Day", "ja": "顕忠日", "zh": "显忠日", "th": "วันรำลึกทหารผ่านศึก"},
    "제헌절": {"ko": "제헌절", "en": "Constitution Day", "ja": "制憲節", "zh": "制宪节", "th": "วันรัฐธรรมนูญ"},
    "광복절": {"ko": "광복절", "en": "Liberation Day", "ja": "光復節", "zh": "光复节", "th": "วันปลดปล่อย"},
    "추석": {"ko": "추석", "en": "Chuseok", "ja": "秋夕（チュソク）", "zh": "秋夕（中秋节）", "th": "ชูซ็อก"},
    "개천절": {"ko": "개천절", "en": "National Foundation Day", "ja": "開天節", "zh": "开天节", "th": "วันก่อตั้งชาติ"},
    "한글날": {"ko": "한글날", "en": "Hangul Day", "ja": "ハングルの日", "zh": "训民正音日", "th": "วันฮันกึล"},
    "성탄절": {"ko": "성탄절", "en": "Christmas", "ja": "クリスマス", "zh": "圣诞节", "th": "คริสต์มาส"},
}

_DATE_CUE_KW = [
    "언제", "며칠", "몇일", "몇 일", "날짜", "연휴", "쉬는", "쉬어", "쉬나", "휴일", "휴무",
    "대체공휴일", "공휴일",
    "when is", "what date", "which date", "day off", "days off", "holiday",
]

_NEXT_HOLIDAY_KW = [
    "다음 공휴일", "다음 명절", "이번 달 공휴일", "이번달 공휴일", "가까운 공휴일",
    "next holiday", "next public holiday", "upcoming holiday",
]

_WEEKDAY_KO = ["월", "화", "수", "목", "금", "토", "일"]
_WEEKDAY_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

_holiday_cache: dict[int, list[dict]] = {}


def _extract_holiday_key(question: str) -> str | None:
    q_lower = question.lower()
    for key, (_, kws) in _HOLIDAY_MAP.items():
        for kw in kws:
            if kw in question or kw.lower() in q_lower:
                return key
    return None


def _is_holiday_date_query(question: str) -> bool:
    if any(kw in question or kw.lower() in question.lower() for kw in _NEXT_HOLIDAY_KW):
        return True
    key = _extract_holiday_key(question)
    if not key:
        return False
    q_lower = question.lower()
    return any(kw in question or kw.lower() in q_lower for kw in _DATE_CUE_KW)


def _extract_year(question: str) -> int:
    m = re.search(r"(20\d{2})\s*년?", question)
    if m:
        return int(m.group(1))
    this_year = date.today().year
    q_lower = question.lower()
    if "내년" in question or "next year" in q_lower:
        return this_year + 1
    if "작년" in question or "last year" in q_lower:
        return this_year - 1
    return this_year


async def _fetch_holidays(year: int) -> list[dict]:
    if year in _holiday_cache:
        return _holiday_cache[year]
    if not _HOLIDAY_API_KEY:
        return []
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{_HOLIDAY_API_URL}?ServiceKey={_HOLIDAY_API_KEY}&solYear={year}&_type=json&numOfRows=50"
            )
        if resp.status_code != 200:
            return []
        data = resp.json()
        items = data.get("response", {}).get("body", {}).get("items")
        if not items:
            return []
        item_list = items.get("item", [])
        if isinstance(item_list, dict):
            item_list = [item_list]
        result = [
            {"name": it.get("dateName", ""), "date": str(it.get("locdate", ""))}
            for it in item_list
        ]
        _holiday_cache[year] = result
        return result
    except Exception:
        return []


def _fmt_date(yyyymmdd: str, lang: str) -> str:
    d = datetime.strptime(yyyymmdd, "%Y%m%d").date()
    if lang == "ko":
        return f"{d.month}월 {d.day}일({_WEEKDAY_KO[d.weekday()]})"
    return d.strftime(f"%b %-d ({_WEEKDAY_EN[d.weekday()]})") if os.name != "nt" else \
        f"{d.strftime('%b')} {d.day} ({_WEEKDAY_EN[d.weekday()]})"


_HOLIDAY_I18N: dict[str, dict[str, str]] = {
    "ko": {
        "single": "**{name}**은(는) {year}년 {dates}예요.",
        "range": "**{name}** 연휴는 {year}년 {start} ~ {end}이에요.",
        "sub": "\n대체공휴일은 {sub_dates}예요.",
        "next": "다음 공휴일은 **{name}**, {date}이에요.",
        "not_found": "해당 공휴일 날짜 정보를 못 찾았어요 🐯 연도를 다시 확인해 주실래요?",
    },
    "en": {
        "single": "**{name}** falls on {dates}, {year}.",
        "range": "**{name}** runs from {start} to {end}, {year}.",
        "sub": "\nThe substitute holiday is on {sub_dates}.",
        "next": "The next public holiday is **{name}**, {date}.",
        "not_found": "Couldn't find that holiday's date info 🐯 Could you double check the year?",
    },
    "ja": {
        "single": "**{name}**は{year}年{dates}です。",
        "range": "**{name}**の連休は{year}年{start}〜{end}です。",
        "sub": "\n代替休日は{sub_dates}です。",
        "next": "次の祝日は**{name}**、{date}です。",
        "not_found": "その祝日の日付情報が見つかりませんでした 🐯 年を確認してもらえますか？",
    },
    "zh": {
        "single": "**{name}**是{year}年{dates}。",
        "range": "**{name}**假期是{year}年{start}到{end}。",
        "sub": "\n补休日是{sub_dates}。",
        "next": "下一个公休日是**{name}**，{date}。",
        "not_found": "没能找到该节日的日期信息 🐯 可以再确认一下年份吗？",
    },
    "th": {
        "single": "**{name}** ตรงกับ {dates} ปี {year}",
        "range": "วันหยุด **{name}** อยู่ระหว่าง {start} ถึง {end} ปี {year}",
        "sub": "\nวันหยุดชดเชยคือ {sub_dates}",
        "next": "วันหยุดถัดไปคือ **{name}** วันที่ {date}",
        "not_found": "หาข้อมูลวันที่ของวันหยุดนี้ไม่เจอ 🐯 ช่วยยืนยันปีอีกครั้งได้ไหม",
    },
}


async def get_holiday_answer(question: str, lang: str = "en") -> str | None:
    """공휴일 날짜 질문에 특일 정보 API 기반으로 답한다. 처리 불가 시 None."""
    i18n = _HOLIDAY_I18N.get(lang, _HOLIDAY_I18N["en"])
    key = _extract_holiday_key(question)
    year = _extract_year(question)

    if key:
        api_name, _ = _HOLIDAY_MAP[key]
        display = _HOLIDAY_DISPLAY_NAME.get(key, {}).get(lang, key)

        holidays = await _fetch_holidays(year)
        matches = [h for h in holidays if api_name in h["name"] and "대체" not in h["name"]]
        sub_matches = [h for h in holidays if api_name in h["name"] and "대체" in h["name"]]

        # 아직 그 해 데이터가 공개 전이거나 못 찾으면 다음 해로 폴백
        if not matches:
            year += 1
            holidays = await _fetch_holidays(year)
            matches = [h for h in holidays if api_name in h["name"] and "대체" not in h["name"]]
            sub_matches = [h for h in holidays if api_name in h["name"] and "대체" in h["name"]]

        if not matches:
            return i18n["not_found"]

        dates = sorted(set(h["date"] for h in matches))
        if len(dates) >= 2:
            answer = i18n["range"].format(
                name=display, year=year,
                start=_fmt_date(dates[0], lang), end=_fmt_date(dates[-1], lang),
            )
        else:
            answer = i18n["single"].format(name=display, year=year, dates=_fmt_date(dates[0], lang))

        if sub_matches:
            sub_dates = ", ".join(_fmt_date(d, lang) for d in sorted(set(h["date"] for h in sub_matches)))
            answer += i18n["sub"].format(sub_dates=sub_dates)

        return answer

    # 특정 명절 이름 없이 "다음 공휴일 언제야?" 류
    holidays = await _fetch_holidays(year)
    today_str = date.today().strftime("%Y%m%d")
    upcoming = sorted([h for h in holidays if h["date"] >= today_str], key=lambda h: h["date"])
    if not upcoming:
        holidays_next = await _fetch_holidays(year + 1)
        upcoming = sorted(holidays_next, key=lambda h: h["date"])
    if not upcoming:
        return i18n["not_found"]

    nxt = upcoming[0]
    return i18n["next"].format(name=nxt["name"], date=_fmt_date(nxt["date"], lang))
