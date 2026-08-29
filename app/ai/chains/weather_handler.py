"""날씨 쿼리 처리 — Open-Meteo API."""

import httpx

from app.ai.chains.location_handler import _detect_lang

_WEATHER_KEYWORDS = [
    "날씨", "기온", "온도", "우산", "더워", "추워", "습도", "예보", "흐려", "맑아", "맑음", "흐림",
    "비 와요", "비가 와", "비 온다", "비 올까", "비 예보", "비올까", "비 왔",
    "눈이 와", "눈 와요", "눈 오나요", "눈 올까", "눈 예보", "눈보라", "눈 왔",
    "weather", "temperature", "rain", "umbrella", "humid", "forecast", "snow",
    "is it hot", "so hot outside", "too hot today", "is it cold", "so cold outside", "too cold today",
    "hot today", "cold today", "hot outside", "cold outside",
    "天気", "気温", "雨", "傘", "暑い", "寒い", "湿度", "予報", "雪",
    "天气", "气温", "下雨", "雨伞", "湿度", "预报", "下雪",
    # bare "热"/"冷"는 "热门"(인기있는) 같은 무관한 단어에 부분 문자열로 걸려
    # 날씨 질문으로 오분류되던 문제(2026-08-29, TOUR_KPOP_012). 영어 "hot today"/
    # "cold outside"처럼 구(phrase) 단위로 좁혀서 실사용 케이스만 커버.
    "很热", "太热", "好热", "今天热", "外面热", "很冷", "太冷", "好冷", "今天冷", "外面冷",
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

_WEATHER_I18N: dict[str, dict] = {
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

# 도시명 → (위도, 경도, 표시명)
_CITY_COORDS: dict[str, tuple[float, float, str]] = {
    # 한국어
    "서울": (37.5665, 126.9780, "서울"), "부산": (35.1796, 129.0756, "부산"),
    "대구": (35.8714, 128.6014, "대구"), "인천": (37.4563, 126.7052, "인천"),
    "광주": (35.1595, 126.8526, "광주"), "대전": (36.3504, 127.3845, "대전"),
    "울산": (35.5384, 129.3114, "울산"), "수원": (37.2636, 127.0286, "수원"),
    "성남": (37.4449, 127.1388, "성남"), "고양": (37.6564, 126.8350, "고양"),
    "용인": (37.2411, 127.1776, "용인"), "창원": (35.2279, 128.6811, "창원"),
    "청주": (36.6424, 127.4890, "청주"), "전주": (35.8242, 127.1480, "전주"),
    "천안": (36.8151, 127.1139, "천안"), "제주": (33.4996, 126.5312, "제주"),
    "강릉": (37.7519, 128.8761, "강릉"), "춘천": (37.8747, 127.7342, "춘천"),
    "포항": (36.0190, 129.3435, "포항"), "경주": (35.8562, 129.2247, "경주"),
    "목포": (34.8118, 126.3922, "목포"), "여수": (34.7604, 127.6622, "여수"),
    "순천": (34.9506, 127.4878, "순천"), "구미": (36.1195, 128.3440, "구미"),
    "안산": (37.3219, 126.8310, "안산"), "안양": (37.3943, 126.9568, "안양"),
    # English
    "seoul": (37.5665, 126.9780, "Seoul"), "busan": (35.1796, 129.0756, "Busan"),
    "daegu": (35.8714, 128.6014, "Daegu"), "incheon": (37.4563, 126.7052, "Incheon"),
    "gwangju": (35.1595, 126.8526, "Gwangju"), "daejeon": (36.3504, 127.3845, "Daejeon"),
    "ulsan": (35.5384, 129.3114, "Ulsan"), "suwon": (37.2636, 127.0286, "Suwon"),
    "jeju": (33.4996, 126.5312, "Jeju"), "jeonju": (35.8242, 127.1480, "Jeonju"),
    "gangneung": (37.7519, 128.8761, "Gangneung"), "pohang": (36.0190, 129.3435, "Pohang"),
    "gyeongju": (35.8562, 129.2247, "Gyeongju"), "cheonan": (36.8151, 127.1139, "Cheonan"),
    # 日本語
    "ソウル": (37.5665, 126.9780, "ソウル"), "釜山": (35.1796, 129.0756, "釜山"),
    "済州": (33.4996, 126.5312, "済州島"),
    # 中文
    "首尔": (37.5665, 126.9780, "首尔"), "济州": (33.4996, 126.5312, "济州"),
    # ภาษาไทย
    "โซล": (37.5665, 126.9780, "โซล"), "ปูซาน": (35.1796, 129.0756, "ปูซาน"),
}

_CITY_TITLE_TMPL: dict[str, str] = {
    "ko": "**{city} 날씨** 🌍",
    "en": "**{city} Weather** 🌍",
    "ja": "**{city}の天気** 🌍",
    "zh": "**{city}天气** 🌍",
    "th": "**สภาพอากาศ{city}** 🌍",
}


def _extract_city_coords(question: str) -> tuple[float, float, str] | None:
    """질문에서 도시명을 감지하면 (lat, lng, display_name)을 반환한다."""
    q_lower = question.lower()
    for key, (lat, lng, display) in _CITY_COORDS.items():
        if key in question or key in q_lower:
            return lat, lng, display
    return None


def _city_title(city_name: str, lang: str) -> str:
    tmpl = _CITY_TITLE_TMPL.get(lang, _CITY_TITLE_TMPL["en"])
    return tmpl.format(city=city_name)


_WEATHER_LOCATION_QUESTION_KW = [
    "무슨 지역 날씨", "어디 지역 날씨", "어느 지역 날씨",
    "무슨 지역이야", "어디 지역이야", "어느 지역이야",
    "what location weather", "which city weather", "which area weather",
]


def _is_weather_source_query(question: str) -> bool:
    """'무슨 지역 날씨야?' 처럼 날씨 위치를 묻는 질문 → LLM에 넘겨야 함."""
    return any(kw in question for kw in _WEATHER_LOCATION_QUESTION_KW)


def _is_weather_query(question: str) -> bool:
    q = question.lower()
    # bare "rain"은 "train"(기차) 안에 부분 문자열로 들어있어 "AREX Express Train"
    # 같은 교통 질문을 날씨로 오분류하던 문제(2026-08-29, TOUR_TRANS_013). "rain"
    # 자체는 실사용에 필요해 남기고 "train" 포함 시에만 배제.
    if "rain" in q and "train" in q:
        q = q.replace("train", "")
    return any(kw in q for kw in _WEATHER_KEYWORDS)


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
