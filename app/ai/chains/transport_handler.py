"""교통 관련 쿼리 처리 — 택시 요금, 대중교통, 길찾기."""

import math
import os
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import quote

import httpx

from app.ai.chains.location_handler import _ci_remove, _detect_lang, _geocode_place

_KST = timezone(timedelta(hours=9))

# ─── 택시 ────────────────────────────────────────────────────────────────────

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
_TAXI_DEST_MARKERS = ["까지", " to ", "まで", "到", "去", "ไป"]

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


_TAXI_INFO_KEYWORDS = [
    "scam", "avoid", "tip", "safe", "cheat", "how to use", "사기", "주의", "팁", "이용법",
    # 태국어는 띄어쓰기가 없어 "ค่า"(요금)가 "ค่าย"(기획사)에, "ไป"(가다)가
    # "ทั่วไป"(일반적인)에 부분 문자열로 걸려 택시 요금 질의로 오분류되던 문제
    # (2026-08-29, TOUR_KPOP_005 — "일반 관광객에게 개방된 공간이 있나요" 질문).
    "ทั่วไป", "ค่าย",
]

_INTL_ORIGIN_KEYWORDS = [
    "수완나폼", "수완나품", "suvarnabhumi", "방콕", "bangkok",
    "나리타", "하네다", "오사카", "도쿄", "나고야", "narita", "haneda", "tokyo", "osaka",
    "싱가포르", "changi", "singapore",
    "홍콩", "hong kong", "hongkong",
    "베이징", "상하이", "beijing", "shanghai",
    "타이베이", "taipei",
    "쿠알라룸푸르", "kuala lumpur",
    "하노이", "호치민", "hanoi", "ho chi minh",
    "자카르타", "jakarta",
    "뉴욕", "로스앤젤레스", "new york", "los angeles",
    # 도시명이 아니라 나라 이름만 말하는 경우도 많음 ("태국 얼마나 걸려" 등) —
    # 도시 목록만으로는 못 잡아서 장소 검색으로 잘못 새는 문제가 있었음.
    "태국", "thailand", "일본", "japan", "중국", "china",
    "대만", "타이완", "taiwan", "말레이시아", "malaysia",
    "베트남", "vietnam", "인도네시아", "indonesia", "필리핀", "philippines",
    "인도", "india", "미국", "usa", "america",
]

_INTL_FLIGHT_TIME_KW = [
    "얼마나 걸려", "몇 시간", "몇시간", "비행시간", "flight time", "how long", "how many hours",
    "何時間", "かかる", "飞多久", "需要多久", "ใช้เวลา", "กี่ชั่วโมง", "นานไหม",
    "กี่ชม", "เวลาบิน", "บินนานไหม", "บินกี่ชม", "mấy tiếng", "bay bao lâu",
]

# 비행 관련 키워드 — 출발지 없이 비행시간만 물어도 감지
_FLIGHT_GENERIC_KW = [
    "비행기", "비행", "flight", "fly", "plane", "airplane",
    "飛行機", "フライト", "飞机", "航班",
    "เครื่องบิน", "บิน", "เที่ยวบิน",
    "máy bay", "chuyến bay",
]

_INTL_FLIGHT_RESPONSE: dict[str, str] = {
    "ko": (
        "비행시간은 항공사·경유 여부에 따라 달라져서 정확한 숫자를 드리기가 어려워요.\n\n"
        "Google Flights나 Skyscanner에서 출발지·날짜 입력하면 바로 확인할 수 있어요!\n\n"
        "한국 도착 후 필요한 것 있으면 뭐든 도와드릴게요 🐯"
    ),
    "en": (
        "Flight times vary by airline and whether it's direct or connecting, "
        "so I can't give you an exact number.\n\n"
        "Check Google Flights or Skyscanner with your departure date for accurate info!\n\n"
        "Once you're in Korea, I'm here to help with anything you need 🐯"
    ),
    "ja": (
        "フライト時間は航空会社や乗り継ぎの有無によって異なるため、正確な時間をお伝えするのが難しいです。\n\n"
        "Google FlightsやSkyscannerで出発地・日程を入力して確認してみてください！\n\n"
        "韓国到着後に必要なことがあれば何でもお手伝いします 🐯"
    ),
    "zh": (
        "飞行时间因航空公司和是否转机而不同，很难给出精确数字。\n\n"
        "请在 Google Flights 或 Skyscanner 上输入出发地和日期确认！\n\n"
        "到达韩国后有任何需要都可以来找我 🐯"
    ),
    "th": (
        "เวลาบินขึ้นอยู่กับสายการบินและเที่ยวบินตรงหรือต่อเครื่อง จึงยากที่จะบอกตัวเลขแน่นอน\n\n"
        "ลองเช็คใน Google Flights หรือ Skyscanner โดยใส่ต้นทางและวันที่ดูนะคะ!\n\n"
        "พอมาถึงเกาหลีแล้ว มีอะไรให้ช่วยบอกได้เลย 🐯"
    ),
    "vi": (
        "Thời gian bay phụ thuộc vào hãng hàng không và bay thẳng hay nối chuyến, "
        "nên mình khó đưa ra con số chính xác.\n\n"
        "Hãy kiểm tra trên Google Flights hoặc Skyscanner với ngày khởi hành của bạn nhé!\n\n"
        "Khi đến Hàn Quốc, cần gì cứ hỏi mình 🐯"
    ),
}


def is_intl_flight_query(question: str) -> bool:
    q = question.lower()
    has_intl = any(kw in q for kw in _INTL_ORIGIN_KEYWORDS)
    has_flight_time = any(kw in q for kw in _INTL_FLIGHT_TIME_KW)
    has_flight_generic = any(kw in q for kw in _FLIGHT_GENERIC_KW)
    # 케이스 1: 출발지 + 비행시간 키워드 (기존)
    # 케이스 2: 비행 키워드 + 시간 키워드 (출발지 없이도 감지)
    return (has_intl and has_flight_time) or (has_flight_generic and has_flight_time)


def _is_taxi_query(question: str) -> bool:
    q = question.lower()
    if any(kw in q for kw in _TAXI_INFO_KEYWORDS):
        return False
    # 국제 출발지가 명시된 경우 ("수완나폼에서 인천까지" 등) 택시 계산 제외
    m = re.search(r'(.+?)에서', q)
    if m and any(kw in m.group(1) for kw in _INTL_ORIGIN_KEYWORDS):
        return False
    has_taxi = any(kw in q for kw in _TAXI_KEYWORDS)
    has_dest = any(d in q for d in _TAXI_DEST_MARKERS)
    if has_taxi and has_dest:
        return True
    if any(c in q for c in _TAXI_COST_KEYWORDS) and has_dest:
        return True
    # 짧은 follow-up: "광화문까지는요?" 같은 패턴
    if has_dest and len(q.strip()) <= 15 and re.search(r'.+까지[는]?[요?]?$', q):
        return True
    return False


_COLLOQUIAL_ORIGIN_RE = re.compile(r'^(?:지금\s*)?(?:여기|거기|저기)\s*(?:에서|서)\s+')


def _strip_colloquial_origin(text: str) -> str:
    """'여기서'/'지금 여기서'처럼 '에서'라는 글자를 포함하지 않는 구어체 출발지
    표현을 목적지 추출 전에 제거한다. 그대로 두면 '에서' 리터럴 매칭 정규식에
    걸리지 않아 출발지 텍스트가 목적지에 그대로 섞여 들어간다."""
    return _COLLOQUIAL_ORIGIN_RE.sub('', text, count=1)


def _extract_dest_text(question: str) -> str:
    remove_words = sorted([
        "택시비", "택시 요금", "택시", "요금", "얼마나", "얼마야", "얼마예요", "얼마",
        "taxi fare", "taxi", "cab fare", "cab", "fare", "cost", "how much",
        "タクシー代", "タクシー料金", "タクシー", "料金", "いくら",
        "出租车费", "打车费", "出租车", "打车", "计程车", "费用", "多少钱", "多少",
        "ค่าแท็กซี่", "แท็กซี่", "ค่า",
    ], key=len, reverse=True)
    q = _strip_colloquial_origin(question)
    q = _ci_remove(q, remove_words)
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


async def _get_route(lat1: float, lng1: float, lat2: float, lng2: float) -> tuple[int, int]:
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(
                f"{_OSRM_URL}/{lng1},{lat1};{lng2},{lat2}",
                params={"overview": "false"},
            )
        if resp.status_code == 200:
            routes = resp.json().get("routes", [])
            if routes:
                return int(routes[0]["distance"]), int(routes[0]["duration"] * 1.3)
    except Exception:
        pass
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    dφ, dλ = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(dλ / 2) ** 2
    dist = int(6371000 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)) * 1.35)
    return dist, int(dist / (25000 / 3600))


def _calc_taxi_fare(distance_m: int, duration_s: int) -> dict:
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


# ─── 대중교통 요금 ────────────────────────────────────────────────────────────

_TRANSIT_FARE_KEYWORDS = [
    "지하철 요금", "버스 요금", "교통비", "교통 요금", "지하철 얼마", "버스 얼마", "티머니 요금", "티머니 얼마",
    "subway fare", "metro fare", "bus fare", "transit fare", "t-money fare", "t-money cost", "tmoney fare",
    "地下鉄料金", "バス料金", "電車料金", "地下鉄いくら",
    "地铁多少", "公交多少", "交通费", "地铁费",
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
    # "티머니go" 앱(고속버스 예매 앱) 질문이 bare "티머니" 키워드에 걸려 요금표로
    # 오분류되는 것을 방지 — 실제 요금 문의가 아님
    if "티머니go" in q or "tmoneygo" in q or "t-moneygo" in q:
        return False
    return any(kw in q for kw in _TRANSIT_FARE_KEYWORDS)


# ─── 길찾기 ──────────────────────────────────────────────────────────────────

_NAV_KEYWORDS = [
    "어떻게 가요", "어떻게 가", "어떻게 갈", "가려면",
    "가는 길", "가는 방법", "가는 법", "이동 방법",
    "대중교통으로", "지하철로 가", "길찾기",
    "how to get to", "how do i get to", "directions to", "transit to",
    "take the subway to", "take the bus to",
    "行き方", "どうやって行", "電車で行",
    "怎么去", "如何去", "坐地铁",
    "ไปยังไง", "เดินทางไป", "วิธีไป",
    # 베트남어 길찾기 표현 누락 (2026-09-04, ODsay 연동 테스트 중 발견) — 다른 5개
    # 언어는 다 있는데 베트남어만 빠져있어서 "어떻게 가요?"에 해당하는 베트남어
    # 질문이 길찾기로 아예 분류되지 않던 문제.
    "cách đi đến", "cách đi tới", "làm sao để đến", "làm thế nào để đến",
    "đường đi đến", "đi như thế nào",
]

# A에서 B까지 명시 패턴 — 교통 키워드 없이도 길찾기로 강제 분류
_AB_ROUTE_RE = re.compile(r'\S+에서\s+.+?까지')

# 출발지 없이 "OO까지 얼마나 걸려" 형태로만 묻는 경우 — "공항"처럼 장소
# 키워드지만 카카오 카테고리 코드가 없는 단어면 _is_location_query가 걸러도
# cat_code가 안 잡혀 원문 그대로 카카오 키워드 검색으로 새는 문제가 있었음
# (예: "공항까지 얼마나 걸려" -> 검색창에 원문 그대로 들어감). 길찾기 응답이
# 국제선 비행시간 질문(is_intl_flight_query, 먼저 체크됨)보다는 뒤에서 걸리므로
# "태국 얼마나 걸려" 같은 케이스와는 충돌하지 않는다.
_DEST_DURATION_RE = re.compile(
    r'\S+까지\s*(?:얼마나\s*걸(?:려|리|릴)|몇\s*시간|몇시간|소요\s*시간|소요시간)'
    r'|how long (?:does it take )?to (?:get|go|drive|walk|travel) to\s+\S+',
    re.IGNORECASE,
)

# 부정/면제 맥락이면 길찾기 라우터 진입 금지 (예: "안가는 방법", "군대 면제")
_NAV_NEGATION_RE = re.compile(
    r"안\s*가[는법방]|못\s*가[는법방]|군대\s*면제|면제.*방법|대체복무|병역\s*면제|안\s*가요|못\s*가요"
)

# 역 구내 반대편 플랫폼·환승 규정 질문이 "가려면" 키워드에 걸려 지도 링크로
# 오분류되는 것을 방지 — 목적지로의 길찾기가 아니라 무료 환승 규정을 묻는 질문
_NAV_RULE_EXCLUDE_RE = re.compile(r"반대\s*방향|반대편|플랫폼|무료\s*환승|환승\s*처리")

# 인천/김포공항 → 서울 교통수단 정보 질문 — navigation 링크 대신 RAG(AREX/버스 안내) 처리
_AIRPORT_KW = ["인천공항", "김포공항", "仁川机场", "金浦机场", "仁川空港", "金浦空港", "incheon airport", "gimpo airport"]
_SEOUL_DEST_KW = ["서울", "seoul", "首尔", "首爾", "ソウル"]

_NAV_I18N: dict[str, dict] = {
    "en": {
        "title": "🗺️ Getting to",
        "summary": "Tap a button to open transit directions",
        "google": "Google Maps", "naver": "Naver Maps",
        "tip": "Naver Maps is recommended for Korean transit 🇰🇷",
        "no_dest": "📍 Where do you want to go? (e.g. 'how to get to Gyeongbokgung')",
    },
    "ko": {
        "title": "🗺️",
        "summary": "버튼을 눌러 지도 앱으로 바로 열어보세요",
        "google": "구글 지도", "naver": "네이버 지도",
        "tip": "한국 대중교통은 네이버 지도가 더 정확해요 🇰🇷",
        "no_dest": "📍 어디로 가시나요? (예: '경복궁 어떻게 가요')",
    },
    "ja": {
        "title": "🗺️",
        "summary": "ボタンをタップしてマップを開いてください",
        "google": "Google マップ", "naver": "Naver マップ",
        "tip": "韓国の公共交通には Naver Maps がおすすめです 🇰🇷",
        "no_dest": "📍 どこへ行きますか？(例：「景福宮の行き方」)",
    },
    "zh": {
        "title": "🗺️ 前往",
        "summary": "点击按钮在地图中查看路线",
        "google": "谷歌地图", "naver": "Naver地图",
        "tip": "在韩国，Naver地图的公共交通路线更准确 🇰🇷",
        "no_dest": "📍 您要去哪里？(例如：「怎么去景福宫」)",
    },
    "th": {
        "title": "🗺️ เดินทางไป",
        "summary": "กดปุ่มเพื่อเปิดแผนที่และดูเส้นทาง",
        "google": "Google Maps", "naver": "Naver Maps",
        "tip": "Naver Maps แนะนำสำหรับระบบขนส่งเกาหลี 🇰🇷",
        "no_dest": "📍 คุณต้องการไปที่ไหน? (เช่น 'วิธีไปคยองบกกุง')",
    },
}


def _extract_nav_origin(question: str) -> str | None:
    """'A에서 B까지' 패턴에서 출발지(A)를 추출한다."""
    m = re.search(r'(.+?)\s*에서\s+', question)
    if m:
        origin = m.group(1).strip()
        _non_origins = {"거기", "여기", "저기", "어디", "집", "학교", "회사"}
        if len(origin) >= 2 and origin not in _non_origins:
            return origin
    return None


def _is_navigation_query(question: str) -> bool:
    q = question.lower()
    if _NAV_NEGATION_RE.search(q):
        return False
    if _NAV_RULE_EXCLUDE_RE.search(q):
        return False
    # 인천/김포공항 → 서울 교통수단 질문은 RAG 처리 (지도 링크 아닌 AREX/버스 안내 필요)
    if any(kw in q for kw in _AIRPORT_KW) and any(kw in q for kw in _SEOUL_DEST_KW):
        return False
    # A에서 B까지 명시 패턴은 키워드 없어도 길찾기로 강제 분류
    if _AB_ROUTE_RE.search(question):
        return True
    # 출발지 없이 "OO까지 얼마나 걸려"만 있어도 길찾기로 분류
    if _DEST_DURATION_RE.search(q):
        return True
    return any(kw in q for kw in _NAV_KEYWORDS)


def _extract_nav_dest(question: str) -> str:
    q = _strip_colloquial_origin(question)
    # A에서 B까지 패턴: B(목적지)만 추출
    m = re.search(r'에서\s+(.+?)\s*까지', q)
    if m:
        return m.group(1).strip()
    # 출발지 없이 "B까지"만 있는 경우 — 이 fallback이 없으면 "얼마나 걸려" 같은
    # 까지 뒤 질문 문구가 목적지에 그대로 새어 들어감
    m = re.search(r'(.+?)\s*까지', q)
    if m:
        return m.group(1).strip()
    remove_nav = sorted([
        "어떻게 가요", "어떻게 가", "어떻게 갈", "가는 법", "가는 방법", "가는 길", "가려면",
        "이동 방법", "대중교통으로", "지하철로 가", "버스로 가", "길찾기",
        "how to get to", "how do i get to", "how to go to", "directions to",
        "transit to", "take the subway to", "take the bus to",
        "行き方", "どうやって行く", "電車で行く",
        "怎么去", "如何去", "坐地铁去",
        "ไปยังไง", "เดินทางไป", "วิธีไป",
        "cách đi đến", "cách đi tới", "làm sao để đến", "làm thế nào để đến",
        "đường đi đến", "đi như thế nào",
    ], key=len, reverse=True)
    q = _ci_remove(q, remove_nav)
    # "ホンデの行き方"처럼 목적지 뒤에 붙는 일본어 속격 조사 "の"가 "行き方" 제거 후에도
    # 남아 지오코딩에 실패하는 문제(2026-09-04, ODsay 연동 테스트 중 발견) — 끝에 남은
    # "の"도 함께 제거한다.
    return re.sub(r'[\s]+', ' ', q).strip("? ？。.の").strip()


async def _resolve_nav_coords(
    question: str, lat: float | None, lng: float | None
) -> tuple[str | None, str | None, tuple[float, float] | None, tuple[float, float] | None]:
    """길찾기 질문에서 출발지/목적지 텍스트와 좌표를 추출한다.

    _build_nav_links와 ODsay 상세 경로 조회(_get_odsay_route)가 같은 좌표를
    중복 지오코딩하지 않도록 공통으로 뽑아 쓴다."""
    # A→B 패턴: 출발지·목적지 각각 추출 (명시 출발지가 GPS보다 최우선)
    origin_text = _extract_nav_origin(question)
    dest_text = _extract_nav_dest(question)
    if not dest_text:
        return origin_text, dest_text, None, None

    dest_coords = await _geocode_place(dest_text)

    # 출발지 좌표: 텍스트 명시 > GPS (명시된 출발지 최우선)
    if origin_text:
        origin_coords = await _geocode_place(origin_text)
        if origin_coords is None and lat is not None and lng is not None:
            origin_coords = (lat, lng)  # geocoding 실패 시 GPS fallback
    elif lat is not None and lng is not None:
        origin_coords = (lat, lng)
    else:
        origin_coords = None

    return origin_text, dest_text, origin_coords, dest_coords


async def _build_nav_links(
    question: str,
    lat: float | None,
    lng: float | None,
    resolved: tuple[str | None, str | None, tuple[float, float] | None, tuple[float, float] | None] | None = None,
) -> tuple[str, str, str] | None:
    """목적지 지도 딥링크(구글/네이버)를 생성한다. 목적지 추출 실패 시 None을 반환한다."""
    if resolved is not None:
        origin_text, dest_text, origin_coords, dest_coords = resolved
    else:
        origin_text, dest_text, origin_coords, dest_coords = await _resolve_nav_coords(question, lat, lng)
    if not dest_text:
        return None

    if origin_coords and dest_coords:
        gmaps = (
            f"https://www.google.com/maps/dir/?api=1"
            f"&origin={origin_coords[0]},{origin_coords[1]}"
            f"&destination={dest_coords[0]},{dest_coords[1]}"
            f"&travelmode=transit"
        )
    elif origin_coords:
        gmaps = (
            f"https://www.google.com/maps/dir/?api=1"
            f"&origin={origin_coords[0]},{origin_coords[1]}"
            f"&destination={quote(dest_text)}"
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

    # Naver Maps 웹 길찾기 URL
    # 형식: /v5/directions?from={name}&fromX={lng}&fromY={lat}&to={name}&toX={lng}&toY={lat}&menu=route
    # Naver 좌표계: X=경도(lng), Y=위도(lat)
    origin_label = origin_text or "현재 위치"
    if origin_coords and dest_coords:
        naver = (
            f"https://map.naver.com/v5/directions"
            f"?from={quote(origin_label)}&fromX={origin_coords[1]}&fromY={origin_coords[0]}"
            f"&to={quote(dest_text)}&toX={dest_coords[1]}&toY={dest_coords[0]}"
            f"&menu=route"
        )
    elif dest_coords:
        naver = (
            f"https://map.naver.com/v5/directions"
            f"?to={quote(dest_text)}&toX={dest_coords[1]}&toY={dest_coords[0]}"
            f"&menu=route"
        )
    else:
        naver = f"https://map.naver.com/v5/search/{quote(dest_text)}"

    # 타이틀: A → B 표시 (출발지 있을 때)
    title_display = f"{origin_text} → {dest_text}" if origin_text else dest_text

    return title_display, gmaps, naver


# ─── ODsay 상세 대중교통 경로 (역무원 수준 안내) ──────────────────────────────
# 지도 링크만으로는 "몇 호선 타고 몇 정거장 가서 몇 번 출구로 나가세요" 수준의
# 안내가 안 돼서, ODsay 대중교통 길찾기 API로 실제 환승/출구 정보를 붙인다.
# API 키가 없으면(ODSAY_API_KEY 미설정) 조용히 None을 반환하고 기존 지도 링크
# 응답으로 폴백한다 (2026-09-04 도입).
_ODSAY_API_KEY = os.getenv("ODSAY_API_KEY", "")
_ODSAY_URL = "https://api.odsay.com/v1/api/searchPubTransPathT"

_TRANSIT_STEP_I18N: dict[str, dict] = {
    "ko": {
        "title": "🚏 대중교통 안내",
        "walk": "🚶 도보로 {dur}분 이동",
        "subway_board": "🚇 {start}역에서 {line} 승차",
        "subway_ride": "   → {n}개 역 이동 (약 {dur}분)",
        "subway_alight": "   → {end}역 하차",
        "exit": " ({no}번 출구)",
        "bus_board": "🚌 {start}에서 {bus}번 버스 승차",
        "bus_ride": "   → {n}개 정류장 이동 (약 {dur}분)",
        "bus_alight": "   → {end} 하차",
        "summary": "⏱️ 총 소요시간 약 {time}분 · 💳 요금 약 {fare}원",
    },
    "en": {
        "title": "🚏 Transit Directions",
        "walk": "🚶 Walk for {dur} min",
        "subway_board": "🚇 Board {line} at {start} Station",
        "subway_ride": "   → Ride {n} stops (~{dur} min)",
        "subway_alight": "   → Get off at {end} Station",
        "exit": " (Exit {no})",
        "bus_board": "🚌 Board bus {bus} at {start}",
        "bus_ride": "   → Ride {n} stops (~{dur} min)",
        "bus_alight": "   → Get off at {end}",
        "summary": "⏱️ Total ~{time} min · 💳 Fare ~₩{fare}",
    },
    "ja": {
        "title": "🚏 乗り換え案内",
        "walk": "🚶 徒歩で{dur}分移動",
        "subway_board": "🚇 {start}駅で{line}に乗車",
        "subway_ride": "   → {n}駅分移動（約{dur}分）",
        "subway_alight": "   → {end}駅で下車",
        "exit": "（{no}番出口）",
        "bus_board": "🚌 {start}で{bus}番バスに乗車",
        "bus_ride": "   → {n}停留所分移動（約{dur}分）",
        "bus_alight": "   → {end}で下車",
        "summary": "⏱️ 所要時間 約{time}分 · 💳 料金 約{fare}ウォン",
    },
    "zh": {
        "title": "🚏 交通路线指南",
        "walk": "🚶 步行{dur}分钟",
        "subway_board": "🚇 在{start}站乘坐{line}",
        "subway_ride": "   → 乘坐{n}站（约{dur}分钟）",
        "subway_alight": "   → 在{end}站下车",
        "exit": "（{no}号出口）",
        "bus_board": "🚌 在{start}乘坐{bus}路公交车",
        "bus_ride": "   → 乘坐{n}站（约{dur}分钟）",
        "bus_alight": "   → 在{end}下车",
        "summary": "⏱️ 总用时约{time}分钟 · 💳 费用约{fare}韩元",
    },
    "th": {
        "title": "🚏 คำแนะนำการเดินทาง",
        "walk": "🚶 เดิน {dur} นาที",
        "subway_board": "🚇 ขึ้นรถไฟฟ้าสาย {line} ที่สถานี {start}",
        "subway_ride": "   → นั่งไป {n} สถานี (ประมาณ {dur} นาที)",
        "subway_alight": "   → ลงที่สถานี {end}",
        "exit": " (ทางออกที่ {no})",
        "bus_board": "🚌 ขึ้นรถเมล์สาย {bus} ที่ {start}",
        "bus_ride": "   → นั่งไป {n} ป้าย (ประมาณ {dur} นาที)",
        "bus_alight": "   → ลงที่ {end}",
        "summary": "⏱️ ใช้เวลารวมประมาณ {time} นาที · 💳 ค่าโดยสารประมาณ {fare} วอน",
    },
    "vi": {
        "title": "🚏 Hướng dẫn di chuyển",
        "walk": "🚶 Đi bộ {dur} phút",
        "subway_board": "🚇 Lên tàu tuyến {line} tại ga {start}",
        "subway_ride": "   → Đi {n} ga (khoảng {dur} phút)",
        "subway_alight": "   → Xuống tại ga {end}",
        "exit": " (Cửa ra {no})",
        "bus_board": "🚌 Lên xe buýt số {bus} tại {start}",
        "bus_ride": "   → Đi {n} trạm (khoảng {dur} phút)",
        "bus_alight": "   → Xuống tại {end}",
        "summary": "⏱️ Tổng thời gian khoảng {time} phút · 💳 Giá vé khoảng {fare} won",
    },
}


# ODsay 자체 언어 코드 — 실제 API 호출로 확인한 값(2026-09-04):
# 0:한국어 1:영어 2:일본어 3:중국어(간체) 4:중국어(번체) 5:베트남어.
# 태국어는 ODsay가 지원하지 않아 영어(로마자) 역명으로 대체한다.
_ODSAY_LANG_CODE = {"ko": 0, "en": 1, "ja": 2, "zh": 3, "th": 1, "vi": 5}


async def _get_odsay_route(
    origin: tuple[float, float], dest: tuple[float, float], lang: str = "ko"
) -> dict | None:
    """ODsay 대중교통 길찾기 API로 추천 경로(첫 번째 path) 하나를 가져온다."""
    if not _ODSAY_API_KEY:
        return None
    sy, sx = origin
    ey, ex = dest
    params = {
        "SX": sx, "SY": sy, "EX": ex, "EY": ey,
        "apiKey": _ODSAY_API_KEY, "output": "json",
        "lang": _ODSAY_LANG_CODE.get(lang, 1),
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(_ODSAY_URL, params=params)
            data = resp.json()
    except Exception:
        return None
    result = data.get("result")
    if not result or not result.get("path"):
        return None
    return result["path"][0]


def _format_odsay_path(path: dict, lang: str) -> str | None:
    """ODsay 경로 결과를 사람이 읽는 단계별 안내문으로 변환한다."""
    i18n = _TRANSIT_STEP_I18N.get(lang, _TRANSIT_STEP_I18N["en"])
    sub_paths = path.get("subPath") or []
    if not sub_paths:
        return None
    lines = []
    for sp in sub_paths:
        traffic = sp.get("trafficType")
        dur = sp.get("sectionTime", 0) or 0
        if traffic == 3:  # 도보
            if dur > 0:
                lines.append(i18n["walk"].format(dur=dur))
        elif traffic == 1:  # 지하철
            lane = (sp.get("lane") or [{}])[0]
            line_name = lane.get("name") or lane.get("nameKor") or ""
            start = sp.get("startName", "")
            end = sp.get("endName", "")
            n = sp.get("stationCount", 0)
            step = i18n["subway_board"].format(start=start, line=line_name)
            exit_no = sp.get("startExitNo")
            if exit_no:
                step += i18n["exit"].format(no=exit_no)
            lines.append(step)
            lines.append(i18n["subway_ride"].format(n=n, dur=dur))
            alight = i18n["subway_alight"].format(end=end)
            end_exit_no = sp.get("endExitNo")
            if end_exit_no:
                alight += i18n["exit"].format(no=end_exit_no)
            lines.append(alight)
        elif traffic == 2:  # 버스
            lane = (sp.get("lane") or [{}])[0]
            bus_no = lane.get("busNo") or lane.get("busNoKor") or ""
            start = sp.get("startName", "")
            end = sp.get("endName", "")
            n = sp.get("stationCount", 0)
            lines.append(i18n["bus_board"].format(start=start, bus=bus_no))
            lines.append(i18n["bus_ride"].format(n=n, dur=dur))
            lines.append(i18n["bus_alight"].format(end=end))
    if not lines:
        return None
    info = path.get("info") or {}
    total_time = info.get("totalTime", 0)
    fare = info.get("payment", 0)
    summary = i18n["summary"].format(time=total_time, fare=fare)
    body = "\n".join(lines)
    return f"**{i18n['title']}**\n\n{body}\n\n{summary}"


async def _build_nav_response(question: str, lat: float | None, lng: float | None, lang: str) -> str:
    """길찾기 응답 (RAG에 매칭 문서가 없을 때 폴백으로 사용).

    ODsay API로 실제 지하철/버스 환승·출구 정보를 가져올 수 있으면 역무원
    수준의 단계별 안내를 주고, 실패/미설정 시 기존 지도 링크 응답으로 폴백한다."""
    i18n = _NAV_I18N.get(lang, _NAV_I18N["en"])
    resolved = await _resolve_nav_coords(question, lat, lng)
    _, dest_text, origin_coords, dest_coords = resolved
    if not dest_text:
        return i18n["no_dest"]

    odsay_text = None
    if origin_coords and dest_coords:
        path = await _get_odsay_route(origin_coords, dest_coords, lang)
        if path:
            odsay_text = _format_odsay_path(path, lang)

    links = await _build_nav_links(question, lat, lng, resolved=resolved)
    if links is None:
        return i18n["no_dest"]
    title_display, gmaps, naver = links
    links_line = f"[{i18n['google']}]({gmaps})  [{i18n['naver']}]({naver})"

    if odsay_text:
        return f"{odsay_text}\n\n{links_line}"
    return (
        f"**{i18n['title']} {title_display}**\n"
        f"_{i18n['summary']}_\n\n"
        f"{links_line}\n\n"
        f"_{i18n['tip']}_"
    )


async def build_nav_links_block(question: str, lat: float | None, lng: float | None, lang: str) -> str:
    """RAG가 생성한 답변 뒤에 덧붙일 지도 딥링크 블록 (제목 없이 링크+팁만).

    길찾기 질문이 지도 링크만으로 대체되어 코퍼스의 구체적 사실(지하철 노선·출구·
    버스 번호 등)이 통째로 사라지던 문제(2026-08-30, TOUR_KPOP_008 확인) 때문에
    도입 — RAG 답변은 그대로 두고 지도 버튼만 보조 정보로 추가한다."""
    links = await _build_nav_links(question, lat, lng)
    if links is None:
        return ""
    i18n = _NAV_I18N.get(lang, _NAV_I18N["en"])
    _, gmaps, naver = links
    return f"[{i18n['google']}]({gmaps})  [{i18n['naver']}]({naver})\n\n_{i18n['tip']}_"
