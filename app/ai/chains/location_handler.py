"""카카오 로컬 API 기반 장소 검색 + 위치 쿼리 유틸리티."""

import os
import re

import httpx

_kiwi_instance = None
_KIWI_CONTENT_TAGS = {"NNG", "NNP", "XSN", "SL", "SH", "SN"}
_HANGUL_RE = re.compile(r"[가-힣]")


def _kiwi_tokenize(text: str):
    """kiwipiepy 형태소 분석. 실패 시 None 반환(호출부에서 정규식/substring 방식으로 폴백)."""
    global _kiwi_instance
    try:
        from kiwipiepy import Kiwi
        if _kiwi_instance is None:
            _kiwi_instance = Kiwi(num_workers=-1)
        return _kiwi_instance.tokenize(text)
    except Exception:
        return None


def _content_ngrams(tokens) -> set[str]:
    """명사류(콘텐츠) 형태소가 연속되는 구간에서 만들 수 있는 모든 부분 조합을 반환.

    조사/어미로 끊긴 지점은 별도 구간으로 취급해 경계를 넘어 이어붙이지 않는다 —
    이게 없으면 "인천공항철도"가 "인천공항"+"철도" 두 형태소로 분석돼도 다시
    "공항"이라는 부분 문자열을 만들어낼 위험이 있음(형태소 경계를 무시한 채
    이어붙이면 원래 문자열 substring 검사와 다를 게 없어짐).
    """
    ngrams: set[str] = set()
    run: list[str] = []
    for t in tokens:
        if t.tag in _KIWI_CONTENT_TAGS:
            run.append(t.form)
        else:
            for i in range(len(run)):
                for j in range(i + 1, len(run) + 1):
                    ngrams.add("".join(run[i:j]))
            run = []
    for i in range(len(run)):
        for j in range(i + 1, len(run) + 1):
            ngrams.add("".join(run[i:j]))
    return ngrams


def _content_root(word: str) -> str:
    """단어 맨 앞의 명사류(콘텐츠) 형태소만 이어붙여 조사/어미를 제거한 "root"를 만든다.

    콘텐츠 형태소가 하나도 없으면(동사/부사/조사로만 이뤄진 단어면) 빈 문자열을
    반환한다 — "위해"(위하/VV+어/EF), "없이"(없이/MAG), "통해"/"대해"/"관해"/
    "따라"/"인해"(모두 동사 활용형)처럼 지명일 수 없는 후보를 구조적으로 걸러내는
    용도(2026-08-28, 예전엔 이 단어들을 일일이 _NON_PLACE_ROOTS에 등록해야 했음).
    kiwi 분석 실패 시 기존 _KO_JOSA 정규식 방식으로 폴백.
    """
    tokens = _kiwi_tokenize(word)
    if tokens is None:
        return _KO_JOSA.sub("", word)
    root = ""
    for t in tokens:
        if t.tag in _KIWI_CONTENT_TAGS:
            root += t.form
        else:
            break
    return root


def _detect_lang(text: str) -> str:
    """문자 수 카운팅 기반 언어 감지 — 혼합 텍스트에서도 다수 언어 반환."""
    ko = th = ja = zh = vn = latin = 0
    _VN_DIACRITICS = set('ăắằẵặâấầẩẫậđêếềểễệôốồổỗộơớờởỡợưứừửữựýỳỷỹỵĂẮẰẴẶÂẤẦẨẪẬĐÊẾỀỂỄỆÔỐỒỔỖỘƠỚỜỞỠỢƯỨỪỬỮỰÝỲỶỸỴ')
    for c in text:
        if '\uac00' <= c <= '\ud7a3':
            ko += 1
        elif '\u0e01' <= c <= '\u0e5b':
            th += 1
        elif '\u3040' <= c <= '\u30ff':
            ja += 1
        elif '\u4e00' <= c <= '\u9fff':
            zh += 1
        elif c in _VN_DIACRITICS:
            vn += 1
        elif 'a' <= c.lower() <= 'z':
            latin += 1
    # 스크립트 고유 문자가 있으면 가장 많은 것을 반환
    counts = {"ko": ko, "th": th, "ja": ja, "zh": zh, "vi": vn}
    top = max(counts, key=counts.get)
    if counts[top] > 0:
        return top
    return "en"


_LOCATION_KEYWORDS = [
    "맛집", "카페", "음식점", "술집", "근처",
    "막창", "곱창", "대창", "항정살", "막창집", "곱창집",
    "먹을", "갈 곳", "restaurant", "cafe", "nearby", "where to eat",
    "약국", "편의점", "병원", "마트", "슈퍼", "은행", "ATM", "주유소",
    "pharmacy", "convenience store", "hospital", "supermarket",
    # 영어 bare "bank"는 "KBS Music Bank"(K-POP 음악방송) 같은 고유명사와
    # 겹쳐 오탐이 심함(2026-08-29, TOUR_KPOP_001). "은행"/"ATM"으로 충분히 커버됨.
    # 의료 전문과
    "치과", "안과", "피부과", "이비인후과", "정형외과", "내과", "소아과",
    "산부인과", "비뇨기과", "신경과", "정신과", "한의원", "의원", "클리닉",
    "dentist", "dental", "clinic", "dermatology", "ophthalmology",
    # 생활 편의시설
    "문구점", "문구", "서점", "책방", "꽃집", "화원", "세탁소", "미용실", "이발소",
    "사진관", "인쇄소", "복사", "안경점", "안경", "신발", "옷가게", "의류",
    "대리점", "통신사", "수선집", "수선실", "수선", "세탁", "repair", "alteration",
    "stationery", "bookstore", "laundry", "hair salon", "barbershop",
    # 공공기관 · 부동산 · 교통시설
    "시청", "구청", "동사무소", "주민센터", "경찰서", "소방서", "우체국",
    "정부청사", "법원", "검찰청", "세무서", "고용센터", "보건소",
    "출입국", "immigration", "city hall", "police station", "post office",
    "부동산", "공인중개사", "중개사", "real estate",
    "공항", "기차역", "버스터미널", "터미널", "고속버스", "airport", "train station", "bus terminal",
    # 중국어 장소 키워드
    "餐厅", "饭店", "餐馆", "咖啡厅", "咖啡店", "药店", "药局", "医院", "便利店",
    "超市", "银行", "地铁", "酒店", "宾馆", "附近", "旁边", "周边",
    # 브랜드·체인점 (가장 가까운 지점 검색)
    "아트박스", "다이소", "올리브영", "artbox", "daiso",
    "CGV", "cgv", "롯데시네마", "메가박스", "영화관", "cinema", "movie theater",
    # 특수 업종·장소 추천 (샵·가게·시설류)
    "샵", "가게", "상점", "업소", "가자", "갈만한",
    # 영어 bare "store"/"tour"는 "pop-up store"(굿즈 판매), "foreign tourists"
    # 처럼 위치검색이 아닌 일반 언급에도 걸려 오탐이 심함(2026-08-29,
    # TOUR_KPOP_002/001/005/011). "shop"/"convenience store"/한글 "투어"로
    # 실사용 케이스는 충분히 커버됨.
    "shop", "center", "센터",
    "클럽", "club", "스튜디오", "studio",
    "학원", "academy", "다이빙", "diving",
    "스포츠", "sports", "수영", "헬스", "gym",
    "렌탈", "rental", "체험", "투어",
]
_INFO_KEYWORDS = ["기준", "방법", "뜻", "의미", "이유", "차이", "종류", "설명",
                   "어떻게", "이용", "절차", "사용법", "이용법",
                   # "~잖아"는 새 요청이 아니라 직전 답변에 대한 반박/되짚기(rhetorical)
                   # 표현이라 "가깝다고 다 맛집은 아니잖아?"처럼 place 키워드가 섞여 있어도
                   # 새 장소 검색으로 오인식하면 안 됨.
                   "잖아",
                   # 카테고리 명사(카페/편의점/식당/포장마차/올리브영 등)가 정책·결제·건강
                   # 질문의 배경으로만 언급될 때 위치검색으로 새는 문제 (2026-08-28,
                   # 0828_RAGAS 50문항 평가에서 발견: TOUR_FOOD_026~029, TOUR_SHOP_031/032/039).
                   # "근처"/"추천해줘"/"어디야" 같은 실제 위치 요청 신호 없이 이 단어들만
                   # 있으면 장소를 찾는 게 아니라 그 장소에 대한 규정/방법을 묻는 것.
                   "알레르기", "일회용", "플라스틱", "신용카드", "환급", "면세", "혜택",
                   "위챗페이", "알리페이", "라인페이", "환전", "반찬", "팁을", "팁은", "지불",
                   "처방전", "재발급", "분실했을",
                   "what is", "how to", "how do i", "why", "what does", "order food",
                   "tip", "tipping", "etiquette", "custom", "do koreans", "are koreans",
                   "should i", "can i", "do i need", "is it",
                   # 한국어 "~가 뭐야?" 류 질문 누락 (2026-09-04, "갈비가 뭐야?" 오분류
                   # 발견). "what is"는 있었지만 그 한국어 대응 표현이 없어서, 갈비/
                   # 삼겹살/치킨/국밥처럼 _KAKAO_CATEGORY_MAP에도 있는 음식명을 한국어로
                   # "~가 뭐야?"라고 물으면 "어느 동네 근처인지" 위치질의로 오인식됐다.
                   # 영어 "what is galbi?"는 이미 정상 동작했던 것과 대비됨.
                   "뭐야", "뭐예요", "뭐죠", "뭔가요", "뭔지", "무엇인가요",
                   # "생일카페"(팬 카페 대관 행사)/"지하철 광고"(아이돌 응원광고)는
                   # "cafe"/"subway" 부분 문자열 때문에 위치검색으로 오분류되던
                   # 문제(2026-08-29, TOUR_KPOP_003/007) — 실제로는 결제 규정,
                   # 광고 위치 조회 방법을 묻는 것이지 카페/지하철역을 찾는 게 아님.
                   "birthday cafe", "subway ad",
                   # 중국어 정보 의도 키워드
                   "怎么", "什么是", "为什么", "如何", "哪些", "介绍", "说明", "方法", "区别",
                   "需要吗", "小费", "小費",
                   # 일본어 정보 의도 키워드
                   "行き方", "乗り方", "使い方", "とは", "について", "チップ"]

_KAKAO_API_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
_KAKAO_ADDRESS_API_URL = "https://dapi.kakao.com/v2/local/search/address.json"
_KAKAO_CATEGORY_API_URL = "https://dapi.kakao.com/v2/local/search/category.json"
_KAKAO_REST_API_KEY = os.getenv("KAKAO_REST_API_KEY", "")

_REQUEST_VERBS = [
    "알려줘요", "알려줘", "알려주세요",
    "추천해줘요", "추천해줘", "추천해주세요",
    "찾아줘요", "찾아줘", "찾아주세요",
    "어디야", "어디 있어", "어디있어", "어디로", "어디에", "있어?", "있나요", "알려줄래",
    "가는길", "가는 길", "오는길", "가려면", "가려고",
    "where is", "where's", "how do i get to", "how to get to",
    "recommend me", "recommend", "suggest", "find me", "show me",
    "where can i find", "where can i get", "i want", "i need",
    "can you find", "please find", "looking for",
]
_LOCATION_MODIFIERS = ["근처", "근차", "근쳐", "금처", "주변", "인근", "가까운", "nearby", "near me", "near here", "around here", "close to me"]

_KAKAO_CATEGORY_MAP = {
    # FD6: 음식점
    "맛집": "FD6", "식당": "FD6", "음식점": "FD6", "레스토랑": "FD6",
    "술집": "FD6", "포장마차": "FD6", "치킨집": "FD6", "피자집": "FD6",
    "냉면집": "FD6", "국밥집": "FD6", "분식집": "FD6", "밥집": "FD6",
    "칼국수": "FD6", "찌개": "FD6",
    # 구체적 요리명 — _FOOD_TERMS엔 있지만 카테고리 매핑이 없어 category_group_code
    # 필터가 전혀 적용되지 않던 항목들 (2026-08-31, 칼국수→빵집 오분류 버그와 동일 원인).
    # "정식"/"중식"/"일식"/"한식"/"양식"/"분식"/"탕"/"커리"/"치킨"/"빵"처럼 음식 외
    # 뜻(공식적/점심/일식(일식,日蝕)/목욕탕/커리어/겁쟁이 속어/웃음 표현 등)이 있는
    # 단어는 오탐지 위험이 있어 제외 — "치킨집"/"빵집"처럼 애매하지 않은 "집" 접미사
    # 형태로만 커버한다.
    "갈비": "FD6", "곱창": "FD6", "구이": "FD6", "국밥": "FD6", "김밥": "FD6",
    "냉면": "FD6", "대창": "FD6", "덮밥": "FD6", "도시락": "FD6", "돈까스": "FD6",
    "돼지막창": "FD6", "떡볶이": "FD6", "라면": "FD6", "라멘": "FD6", "막창": "FD6",
    "만두": "FD6", "보쌈": "FD6", "볶음": "FD6", "부리또": "FD6", "불고기": "FD6",
    "비빔밥": "FD6", "삼겹살": "FD6", "샌드위치": "FD6", "샤브샤브": "FD6",
    "소곱창": "FD6", "소바": "FD6", "순대": "FD6", "스시": "FD6", "스테이크": "FD6",
    "쌀국수": "FD6", "우동": "FD6", "전골": "FD6", "족발": "FD6", "짜장면": "FD6",
    "짬뽕": "FD6", "초밥": "FD6", "튀김": "FD6", "파스타": "FD6", "피자": "FD6",
    "해물": "FD6", "해산물": "FD6", "항정살": "FD6", "햄버거": "FD6", "버거": "FD6",
    "restaurant": "FD6", "food": "FD6", "bbq": "FD6",
    "burger": "FD6", "chicken": "FD6", "grill": "FD6", "hamburger": "FD6",
    "noodle": "FD6", "pasta": "FD6", "pizza": "FD6", "ramen": "FD6",
    "sandwich": "FD6", "steak": "FD6", "sushi": "FD6",
    # CE7: 카페
    "카페": "CE7", "커피": "CE7", "coffee": "CE7", "cafe": "CE7",
    "디저트카페": "CE7", "빙수": "CE7", "빵집": "CE7", "케이크": "CE7",
    "디저트": "CE7", "아이스크림": "CE7",
    # PM9: 약국
    "약국": "PM9", "pharmacy": "PM9",
    # CS2: 편의점
    "편의점": "CS2", "convenience store": "CS2",
    # HP8: 병원·의원 (치과·안과 등 모든 전문과 + 동물병원 포함)
    "병원": "HP8", "의원": "HP8", "한의원": "HP8", "클리닉": "HP8",
    "치과": "HP8", "안과": "HP8", "피부과": "HP8", "이비인후과": "HP8",
    "정형외과": "HP8", "내과": "HP8", "소아과": "HP8",
    "산부인과": "HP8", "비뇨기과": "HP8", "신경과": "HP8", "정신과": "HP8",
    "동물병원": "HP8", "animal hospital": "HP8", "vet": "HP8",
    "hospital": "HP8", "dental": "HP8", "dentist": "HP8",
    # MT1: 대형마트
    "마트": "MT1", "슈퍼": "MT1", "대형마트": "MT1",
    "supermarket": "MT1", "mart": "MT1",
    # BK9: 은행·ATM (bare "bank"는 _LOCATION_KEYWORDS와 동일 사유로 제외, ATM으로 커버)
    "은행": "BK9", "ATM": "BK9",
    # OL7: 주유소·충전소
    "주유소": "OL7", "충전소": "OL7", "gas station": "OL7",
    # AC5: 학원
    "학원": "AC5", "academy": "AC5",
    # PK6: 주차장
    "주차장": "PK6", "주차": "PK6", "parking": "PK6",
    # SW8: 지하철역
    "지하철역": "SW8", "지하철": "SW8", "subway": "SW8", "metro": "SW8",
    # CT1: 문화시설 (영화관·미술관·박물관·도서관)
    "영화관": "CT1", "cgv": "CT1", "롯데시네마": "CT1", "메가박스": "CT1",
    "cinema": "CT1", "movie theater": "CT1",
    "미술관": "CT1", "박물관": "CT1", "도서관": "CT1",
    "museum": "CT1", "gallery": "CT1", "library": "CT1",
    # AG2: 부동산 중개업소
    "부동산": "AG2", "공인중개사": "AG2", "중개사": "AG2", "real estate": "AG2",
    # PO3: 공공기관
    "시청": "PO3", "구청": "PO3", "동사무소": "PO3", "주민센터": "PO3",
    "경찰서": "PO3", "소방서": "PO3", "우체국": "PO3",
    "정부청사": "PO3", "법원": "PO3", "검찰청": "PO3", "세무서": "PO3",
    "고용센터": "PO3", "보건소": "PO3", "출입국": "PO3",
    "city hall": "PO3", "police station": "PO3", "post office": "PO3", "immigration": "PO3",
    # AT4: 관광명소
    "관광지": "AT4", "명소": "AT4", "관광명소": "AT4",
    # bare "tourist"는 _LOCATION_KEYWORDS와 동일한 이유(2026-08-29)로 제외.
    # "attraction"으로 실사용 케이스 커버.
    "attraction": "AT4",
    # AD5: 숙박
    "호텔": "AD5", "모텔": "AD5", "게스트하우스": "AD5",
    "여관": "AD5", "민박": "AD5", "펜션": "AD5",
    "hotel": "AD5", "motel": "AD5", "hostel": "AD5",
    "accommodation": "AD5", "guesthouse": "AD5",
}

# _LOCATION_KEYWORDS와 _KAKAO_CATEGORY_MAP은 서로 다른 목적(위치질의 여부 판단 vs
# 카카오 카테고리 코드 결정)으로 따로 관리되다 보니, "식당"/"지하철역"/"호텔"처럼
# 카테고리엔 있지만 위치질의 키워드엔 빠진 항목이 계속 생겨서 "근처" 없이 "식당
# 어디야?"라고만 물으면 위치질의로 인식조차 안 되는 문제가 있었다. 둘을 합쳐서
# 어느 한쪽에만 있어도 인식되게 한다.
_ALL_PLACE_KEYWORDS = set(k.lower() for k in _LOCATION_KEYWORDS) | set(k.lower() for k in _KAKAO_CATEGORY_MAP)
_SINGLE_WORD_PLACE_KEYWORDS = [kw for kw in _ALL_PLACE_KEYWORDS if " " not in kw]


def _matches_place_keyword(text: str) -> bool:
    """텍스트에 위치 키워드가 있는지 확인.

    한글 키워드는 형태소 분석 결과 콘텐츠 형태소 조합과 정확히 일치할 때만 인정한다
    (단순 부분 문자열 검사가 아님). "인천공항철도"가 kiwi 분석에서 인천공항/NNP +
    철도/NNG 두 형태소로 나뉘면 "공항"이라는 조합은 만들어지지 않으므로, "공항"
    키워드가 이 복합 고유명사 안에 있다고 오인식하지 않는다(2026-08-28,
    TOUR_TRANS_013 — "인천공항철도 직통열차를 탈 수 있나요?" 같은 교통카드 정책
    질문이 "공항" 부분 문자열 때문에 위치검색으로 오분류되던 문제).
    영어/중국어 키워드나 kiwi 분석 실패 시엔 기존 부분 문자열 방식으로 폴백.
    """
    text_lower = text.lower()
    tokens = _kiwi_tokenize(text_lower)
    if tokens is None:
        return any(kw in text_lower for kw in _SINGLE_WORD_PLACE_KEYWORDS)
    ngrams = _content_ngrams(tokens)
    for kw in _SINGLE_WORD_PLACE_KEYWORDS:
        if _HANGUL_RE.search(kw):
            if kw in ngrams:
                return True
        elif kw in text_lower:
            return True
    return False

_LOCATION_I18N: dict[str, dict] = {
    "ko": {
        "result": "검색 결과예요! 🗺️",
        "near": "근처",
        "dist_note": "거리는 {place} 기준이에요",
        "ask": "어느 동네 근처인지 알려주시면 바로 찾아드릴게요! 😊",
        "fallback_kw": "맛집",
    },
    "en": {
        "result": "search results near you! 🗺️",
        "near": "near",
        "dist_note": "distance measured from {place}",
        "ask": "Which neighborhood? Tell me and I'll search right away! 😊",
        "fallback_kw": "restaurant",
    },
    "ja": {
        "result": "の検索結果です！🗺️",
        "near": "付近",
        "dist_note": "{place}からの距離です",
        "ask": "どのエリアをお探しですか？😊",
        "fallback_kw": "レストラン",
    },
    "zh": {
        "result": "附近搜索结果！🗺️",
        "near": "附近",
        "dist_note": "距离以{place}为基准",
        "ask": "您想在哪个地区搜索？😊",
        "fallback_kw": "餐厅",
    },
    "th": {
        "result": "ผลการค้นหาใกล้เคียง! 🗺️",
        "near": "ใกล้",
        "dist_note": "ระยะทางวัดจาก {place}",
        "ask": "คุณต้องการค้นหาในพื้นที่ไหน? 😊",
        "fallback_kw": "ร้านอาหาร",
    },
    "vi": {
        "result": "kết quả tìm kiếm gần đây! 🗺️",
        "near": "gần",
        "dist_note": "khoảng cách tính từ {place}",
        "ask": "Bạn muốn tìm ở khu vực nào? 😊",
        "fallback_kw": "nhà hàng",
    },
}

_LABEL_I18N: dict[str, dict] = {
    "ko": {"addr": "주소", "phone": "전화", "map": "카카오맵", "nav": "길찾기"},
    "en": {"addr": "Address", "phone": "Phone", "map": "KakaoMap", "nav": "Directions"},
    "ja": {"addr": "住所", "phone": "電話", "map": "KakaoMap", "nav": "ルート案内"},
    "zh": {"addr": "地址", "phone": "电话", "map": "KakaoMap", "nav": "导航"},
    "th": {"addr": "ที่อยู่", "phone": "โทร", "map": "KakaoMap", "nav": "นำทาง"},
    "vi": {"addr": "Địa chỉ", "phone": "SĐT", "map": "KakaoMap", "nav": "Chỉ đường"},
}

_FOOD_TERMS = {
    "햄버거", "버거", "피자", "치킨", "삼겹살", "족발", "보쌈", "갈비", "불고기",
    "냉면", "국밥", "떡볶이", "짜장면", "짬뽕", "라면", "김밥", "순대", "곱창",
    "막창", "대창", "항정살", "소곱창", "돼지막창",
    "초밥", "스시", "파스타", "스테이크", "샌드위치", "돈까스", "쌀국수", "칼국수",
    "만두", "샤브샤브", "우동", "소바", "라멘", "비빔밥", "덮밥", "정식", "찌개",
    "탕", "구이", "볶음", "튀김", "전골", "도시락", "빵", "케이크", "디저트",
    "아이스크림", "빙수", "타코", "부리또", "커리", "burger", "pizza",
    "hamburger", "chicken", "sushi", "steak", "pasta", "sandwich", "ramen",
    "noodle", "rice", "bbq", "grill",
    # 요리 종류 (일식집·중식당·중국집 등 XX집/XX당 패턴 포함)
    "일식", "중식", "한식", "양식", "분식", "해산물", "해물", "육류",
    "중국", "일본", "태국", "인도", "베트남", "멕시코", "이탈리아", "프랑스", "스페인",
    "japanese", "chinese", "korean food", "western food", "thai", "indian", "vietnamese",
}

_PLACE_STRIP_PARTICLES = ["은요", "는요", "이요", "있어요", "있나요", "있어", "에서", "에", "요",
                          "놀러가려는데", "놀러가는데", "가려는데", "가는데", "갈건데", "갈거야"]
_NON_PLACE_ROOTS = {
    "어디", "여기", "거기", "저기", "이곳", "저곳", "where", "here", "there",
    "무슨", "어떤", "어느", "뭔", "몇", "얼마", "왜", "누구",
    "아침", "저녁", "오늘", "내일", "지금", "언제",
    # 국가명·범위어·연결어 — "한국 카페", "약국에서 처방전 없이", "경찰서에서 재발급을
    # 위해"처럼 카테고리 명사 바로 앞에 흔히 오지만 지명이 아닌 단어들 (2026-08-28
    # 지역검색 오탐지 회귀 수정: _extract_nearby_place가 이 단어들을 업체명으로
    # 오인해 엉뚱한 카카오 검색을 트리거하는 문제가 있었음).
    "한국", "국내", "해외", "우리나라",
    "위해", "없이", "통해", "대해", "관해", "따라", "인해", "야시장",
}
_KO_JOSA = re.compile(r"[은는이가을를에서도만으로]$")
_DESTINATION_VERB_RE = re.compile(
    r'(\S{2,8}?)\s*(?:놀러가려는데|놀러가는데|여행가려는데|방문하려는데|가려는데|갈건데|갈거야|갈거에요|갈예정인데)'
)

# 시/도 단위 지역명 — "대전에는 미분당이 있어?"처럼 지역명이 먼저 오면
# _extract_nearby_place가 지역명 자체를 업체명으로 오인하는 문제, 그리고 카카오
# 검색 결과가 실제로 그 지역 소속인지 확인하는 용도로 사용.
_KOREA_REGIONS: list[tuple[str, tuple[str, ...]]] = [
    ("서울", ("서울",)), ("부산", ("부산",)), ("대구", ("대구",)),
    ("인천", ("인천",)), ("광주", ("광주",)), ("대전", ("대전",)),
    ("울산", ("울산",)), ("세종", ("세종",)), ("경기", ("경기",)),
    ("강원", ("강원",)), ("충북", ("충북", "충청북도")), ("충남", ("충남", "충청남도")),
    ("전북", ("전북", "전라북도")), ("전남", ("전남", "전라남도")),
    ("경북", ("경북", "경상북도")), ("경남", ("경남", "경상남도")), ("제주", ("제주",)),
]
_REGION_NAMES = tuple(name for name, _ in _KOREA_REGIONS)


def _extract_region(text: str) -> tuple[str, tuple[str, ...]] | None:
    """질문에서 시/도 단위 지역명을 찾아 (검색용 표기, 주소 매칭용 별칭들)을 반환."""
    for name, aliases in _KOREA_REGIONS:
        if any(a in text for a in aliases):
            return name, aliases
    return None


# 시/도(_KOREA_REGIONS) 목록에 없는 구/동/역 단위 수식어도 같은 문제를 일으킨다
# (예: "서초구 미분당" -> "서초구"를 업체명으로 오인). 모든 행정동/역 이름을
# 사전에 등록할 수는 없으므로, 흔한 행정구역·역 접미사로 대신 감지한다.
_LOCATION_PREFIX_SUFFIX_RE = re.compile(r'^(\S{1,8}?(?:역|동|구|읍|면|리|로))(?=\s|$)')

# "충무로"/"을지로"처럼 도로명이 "로"로 끝나면 _KO_JOSA가 그 "로"를 조사("~로 가다"
# 등)로 착각해 "충무" 등으로 잘라먹는다 — 후보 단어 전체가 지역 접미사로 끝나는
# 패턴이면 _extract_nearby_place 마지막 조사 제거 단계를 건너뛰기 위한 가드.
_LOCATION_SUFFIX_WORD_RE = re.compile(r'^\S{1,7}(?:역|동|구|읍|면|리|로)$')


def _extract_location_prefix(text: str) -> str | None:
    """문장 맨 앞에 오는 지역 수식어(시/도 지역명 또는 '~구/~동/~역' 등)를 감지한다.

    시/도 지역명은 _extract_region으로 먼저 확인(주소 대조용 별칭 정보가 있어
    region_mismatch 검증에도 쓰임)하고, 없으면 구/동/역 접미사 패턴으로 감지한다.
    후자는 검색어 보강(카카오 쿼리에 같이 넣기) 용도로만 쓰고 별칭 정보가 없어
    region_mismatch 검증에는 쓰지 않는다.
    """
    stripped = text.strip()
    region_match = _extract_region(stripped)
    if region_match:
        return region_match[0]
    m = _LOCATION_PREFIX_SUFFIX_RE.match(stripped)
    if m:
        return m.group(1)
    return None


def _strip_leading_location_prefix(text: str, prefix: str) -> str:
    """문장 맨 앞의 지역 수식어(prefix)를 제거한다."""
    stripped = text.strip()
    if stripped.startswith(prefix):
        return stripped[len(prefix):].lstrip()
    return stripped


def _get_category_code(query: str) -> str | None:
    lower = query.lower()
    for kw, code in _KAKAO_CATEGORY_MAP.items():
        if kw in lower:
            return code
    return None


# 카카오 category API는 같은 category_group_code 안에 여러 하위 업종을 묶어서 반환한다
# (HP8="병원"엔 치과·한의원·동물병원이, FD6="음식점"엔 술집·치킨집·카페 아닌 모든 식당이
# 다 같이 들어있음). 그래서 "치과"/"술집"처럼 구체적인 하위 업종을 물어보면 category API
# 대신 카카오 keyword 검색으로 넘겨야 한다 — keyword 검색은 카카오 자체 색인이
# "정신과"→"정신건강의학과" 같은 정식명까지 알아서 매칭해주고, "술집"/"치킨집" 같은
# FD6 하위어도 실측해보면 정확히 걸러줌 (2026-08-27 확인).
# 코드별로 "이 정도는 그냥 다 보여줘도 되는 포괄어"만 예외로 category 반경검색을 쓴다.
_CATEGORY_GENERIC_TERMS: dict[str, set[str]] = {
    "HP8": {"병원", "의원", "클리닉", "hospital", "clinic"},
    "FD6": {"맛집", "식당", "음식점", "레스토랑", "restaurant", "food"},
}


_EN_SEARCH_TERM_FIX = {"dentist": "치과", "vet": "동물병원"}


def _get_specific_term(query: str, cat_code: str) -> str | None:
    generic = _CATEGORY_GENERIC_TERMS.get(cat_code)
    if generic is None:
        return None
    lower = query.lower()
    for kw, code in _KAKAO_CATEGORY_MAP.items():
        if code == cat_code and kw not in generic and kw in lower:
            return kw
    return None


def _ci_remove(text: str, phrases) -> str:
    """대소문자 구분 없이 구문들을 제거한다. 영어 질문은 "How do I get to..."처럼
    자연스럽게 대소문자가 섞여 있는데, 소문자로만 등록된 구문 목록을 문자 그대로
    str.replace()로 지우면 매칭이 안 돼 그 구문이 그대로 남는 문제가 있었다."""
    for p in phrases:
        text = re.sub(re.escape(p), " ", text, flags=re.IGNORECASE)
    return text


def _clean_kakao_query(query: str, strip_location_modifiers: bool = False) -> str:
    # 언어 지시문 제거 (chat.py에서 "\n\n[Respond...]" 형태로 추가됨)
    query = re.sub(r"\n\n\[.*$", "", query, flags=re.DOTALL)
    query = _ci_remove(query, _REQUEST_VERBS)
    if strip_location_modifiers:
        query = _ci_remove(query, _LOCATION_MODIFIERS)
    return re.sub(r"[\s]+", " ", query).strip()


def _strip_lang_suffix(text: str) -> str:
    """언어 지시문 접미사 제거."""
    return re.sub(r"\n\n\[.*$", "", text, flags=re.DOTALL)


def _is_location_query(question: str) -> bool:
    q = _strip_lang_suffix(question).lower()
    if not _matches_place_keyword(q):
        return False
    if any(kw in q for kw in _INFO_KEYWORDS):
        return False
    return True


def _extract_header_keyword(question: str) -> str:
    lower = question.lower()
    for kw in _KAKAO_CATEGORY_MAP:
        if kw in lower:
            return kw
    cleaned = _clean_kakao_query(question, strip_location_modifiers=True)
    return cleaned if cleaned else "맛집"


def _extract_nearby_place(question: str) -> str | None:
    dest_match = _DESTINATION_VERB_RE.search(question)
    if dest_match:
        dest = dest_match.group(1).strip()
        root = _content_root(dest)
        if root and root not in _NON_PLACE_ROOTS and len(root) >= 2:
            return dest

    text = _ci_remove(question, _REQUEST_VERBS)
    # 여러 단어로 된 키워드("hair salon" 등)는 구 전체를 먼저 통째로 제거한다.
    # 이걸 안 하면 아래 토큰 단위 제거에서 "hair"/"salon" 각 단어가 키워드
    # 전체 문자열을 담지 못해 그대로 남아 가짜 지명("hair")으로 오인식된다.
    for kw in _ALL_PLACE_KEYWORDS:
        if " " in kw:
            text = re.sub(re.escape(kw), " ", text, flags=re.IGNORECASE)
    text = _ci_remove(text, _LOCATION_MODIFIERS)
    for particle in _PLACE_STRIP_PARTICLES:
        text = text.replace(particle, " ")
    text = re.sub(r"[?!.,]", " ", text).strip()
    raw_tokens = text.split()

    def _is_keyword_token(w: str) -> bool:
        return _matches_place_keyword(w)

    anchor_idx = next((i for i, w in enumerate(raw_tokens) if _is_keyword_token(w)), None)
    if anchor_idx is not None:
        # 카테고리/지역 키워드가 문장에 있으면 그 키워드 바로 앞 단어만 후보로 본다.
        # 예전엔 키워드가 포함된 단어들을 통째로 지운 뒤 "문장에서 살아남은 첫 단어"를
        # 후보로 썼는데, 그러면 카테고리 명사와 무관하게 문장 앞쪽에 있던 단어("한국
        # 카페 매장...", "T-money 카드를... 지하철역이나 편의점에서...")가 지명으로
        # 오인되는 문제가 있었다 (2026-08-28, 정책성 질문 9건 오탐지로 발견됨). 앞
        # 단어가 없거나 그마저 키워드 단어면 특정 지명을 언급한 게 아니므로 후보 없음.
        if anchor_idx == 0 or _is_keyword_token(raw_tokens[anchor_idx - 1]):
            return None
        words = [raw_tokens[anchor_idx - 1]]
    else:
        words = raw_tokens

    candidate = None
    for w in words:
        if len(w) < 2:
            continue
        root = _content_root(w)
        if not root or root in _NON_PLACE_ROOTS or w in _NON_PLACE_ROOTS:
            continue
        candidate = w
        break
    if candidate is None:
        return None
    # 조사가 안 떨어져 나온 경우 제거 (e.g. "미분당이 뭐야?" → "미분당이"로 남는 문제).
    # 카카오 검색은 정확한 상호명이어야 매칭되므로 "미분당이"로 조회하면 0건이 나옴.
    # 단, 후보 전체가 "충무로"처럼 지역 접미사로 끝나는 패턴이면 그 마지막 글자는
    # 조사가 아니라 지명의 일부이므로 제거하지 않는다.
    if not _LOCATION_SUFFIX_WORD_RE.match(candidate):
        stripped = _content_root(candidate)
        if len(stripped) >= 2:
            candidate = stripped
    # 음식·카테고리 키워드 자체는 장소명이 아님 (e.g. "햄버거", "카페", "맛집")
    candidate_lower = candidate.lower()
    if (candidate_lower in _KAKAO_CATEGORY_MAP
            or candidate_lower in {kw.lower() for kw in _LOCATION_KEYWORDS}
            or any(ft in candidate_lower for ft in _FOOD_TERMS)):
        return None
    return candidate


async def _geocode_place(place: str) -> tuple[float, float] | None:
    if not _KAKAO_REST_API_KEY or not place.strip():
        return None
    headers = {"Authorization": f"KakaoAK {_KAKAO_REST_API_KEY}"}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                _KAKAO_ADDRESS_API_URL,
                params={"query": place, "size": 1},
                headers=headers,
            )
            docs = resp.json().get("documents", [])
            if docs:
                return float(docs[0]["y"]), float(docs[0]["x"])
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


async def _kakao_lookup_place(
    name: str, region: str | None = None, region_aliases: tuple[str, ...] | None = None
) -> dict | None:
    """업체명으로 카카오 실제 등록 정보(업종·주소·전화)를 조회한다.

    특정 업체 상세 질문(예: "OO 무슨 메뉴 팔아?")에 대해 LLM이 웹검색/자체 지식만으로
    업종·메뉴 등을 지어내는 것을 막기 위해, 카카오 DB의 실체를 먼저 확인하는 용도.

    region이 주어지면 검색어에 지역명을 함께 넣어 매칭 정확도를 높이고, 실제
    반환된 주소가 그 지역이 아니면 region_mismatch로 표시한다 (예: "대전에 미분당
    있어?"인데 실제로는 대구 소재인 경우 — 엉뚱한 지역 결과를 그 지역에 있는 것처럼
    잘못 안내하지 않도록 LLM에게 알려주기 위함).
    """
    if not _KAKAO_REST_API_KEY or not name.strip():
        return None
    query = f"{region} {name}" if region else name
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                _KAKAO_API_URL,
                params={"query": query, "size": 1},
                headers={"Authorization": f"KakaoAK {_KAKAO_REST_API_KEY}"},
            )
        docs = resp.json().get("documents", [])
        if not docs:
            return None
        d = docs[0]
        address = d.get("road_address_name") or d.get("address_name", "")
        return {
            "name": d.get("place_name", ""),
            "category": d.get("category_name", ""),
            "address": address,
            "phone": d.get("phone", ""),
            "url": d.get("place_url", "").replace("http://", "https://"),
            "region_mismatch": bool(region_aliases) and not any(a in address for a in region_aliases),
        }
    except Exception:
        return None


async def _is_kakao_region(word: str) -> bool:
    """이 단어가 실제 행정구역명인지 카카오 주소 API로 확인.

    "강남"/"홍대"처럼 시/도 목록에도 없고 구/동/역 접미사도 없는 지명이 문장 맨
    앞에 오면 여전히 업체명으로 오인된다 (예: "강남에는 미분당이 있어?" -> "강남"을
    업체명으로 검색해 엉뚱한 카카오 결과가 근거로 주입됨). 모든 지명을 사전에 등록할
    수 없으므로, 업체명은 보통 주소 API에 안 걸리고 지명은 걸린다는 성질을 이용해
    런타임에 카카오로 직접 확인한다.
    """
    if not _KAKAO_REST_API_KEY or not word.strip():
        return False
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(
                _KAKAO_ADDRESS_API_URL,
                params={"query": word, "size": 1},
                headers={"Authorization": f"KakaoAK {_KAKAO_REST_API_KEY}"},
            )
        return bool(resp.json().get("documents", []))
    except Exception:
        return False


async def _search_kakao_places(query: str, lat: float | None = None, lng: float | None = None, lang: str = "ko") -> str:
    if not _KAKAO_REST_API_KEY:
        return ""
    try:
        cat_code = _get_category_code(query)
        specific_term = _get_specific_term(query, cat_code) if cat_code else None
        docs: list = []

        if lat is not None and lng is not None and cat_code and not specific_term:
            # 맛집/카페는 "제일 가까운 아무 집"보다 "괜찮은 집"을 원하는 요청이라
            # distance 강제 정렬 대신 카카오 기본 정확도순을 쓴다. 약국/병원 등
            # 실제로 가까운 게 중요한 카테고리는 그대로 거리순 유지.
            sort_mode = "accuracy" if cat_code in ("FD6", "CE7") else "distance"
            for radius in (1000, 2000):
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        _KAKAO_CATEGORY_API_URL,
                        params={
                            "category_group_code": cat_code,
                            "x": lng, "y": lat,
                            "radius": radius, "size": 5, "sort": sort_mode,
                        },
                        headers={"Authorization": f"KakaoAK {_KAKAO_REST_API_KEY}"},
                    )
                docs = resp.json().get("documents", [])
                if docs:
                    break
        else:
            docs = []
            radii = (1000, 2000) if (lat is not None and lng is not None) else (0,)
            # 카카오 keyword 검색은 영어 의료 용어를 대체로 잘 이해하지만("dental",
            # "animal hospital" 등은 정상 매칭) "dentist"/"vet"만은 0건을 반환하는
            # 것을 실측 확인 — 이 둘만 한국어 정식 명칭으로 바꿔서 검색한다.
            if specific_term in _EN_SEARCH_TERM_FIX:
                search_term = _EN_SEARCH_TERM_FIX[specific_term]
            elif specific_term:
                # bare specific_term("찌개")만 그대로 검색어로 쓰면 "부대찌개"처럼 더
                # 구체적인 복합어의 정보가 사라져 카카오가 무관한 동일 대분류 업체(투다리
                # 등 술집 체인)까지 돌려준다(2026-08-31) — 질문에서 specific_term을 포함한
                # 실제 어절 전체("부대찌개")를 뽑아 검색어로 쓴다. 한의원/치과처럼 이미
                # 완전한 단어인 경우는 이 어절이 specific_term 자체와 동일해 기존과 동작이
                # 같다.
                m = re.search(r"\S*" + re.escape(specific_term) + r"\S*", query)
                search_term = re.sub(r"[?!.,~]+$", "", m.group(0)) if m else specific_term
            else:
                search_term = query
            for radius in radii:
                params: dict = {"query": search_term, "size": 15 if specific_term else 5}
                if lat is not None and lng is not None:
                    params["x"] = lng
                    params["y"] = lat
                    params["radius"] = radius
                    params["sort"] = "distance"
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        _KAKAO_API_URL,
                        params=params,
                        headers={"Authorization": f"KakaoAK {_KAKAO_REST_API_KEY}"},
                    )
                docs = resp.json().get("documents", [])
                if specific_term == "한의원":
                    # 카카오 keyword 검색은 한의원 업체에는 category_group_code를 채워주지
                    # 않는 것을 실측 확인(2026-08-27) — category_name 텍스트로 대신 판별
                    docs = [d for d in docs if "한의원" in d.get("category_name", "")][:5]
                elif specific_term:
                    # 키워드 검색은 상호명에 업종 이름만 들어간 무관 업체(치과기공소 등)까지,
                    # 그리고 같은 대분류(category_group_code) 안의 무관 업종(예: "부대찌개"
                    # 검색에 술집 체인 "투다리"·"감자탕"·"순대국밥" 등)까지 잡아낸다.
                    # category_group_code만으로는 세부 메뉴를 구분 못하므로 상호명/세부
                    # 카테고리명에 specific_term이 실제로 포함된 곳만 남긴다. 여기서
                    # 하나도 안 남으면(2026-08-31 재현: 카카오가 이 반경엔 정확히 일치하는
                    # 곳 없이 대분류만 같은 업체를 채워 돌려준 경우) 무관한 업체를 억지로
                    # 보여주는 대신 다음 반경으로 재시도하거나 결과 없음으로 처리한다 —
                    # cat_filtered로 폴백하지 않는다.
                    # "분식집"/"냉면집"/"국밥집"처럼 "-집"이 붙은 검색어는 카카오의 실제
                    # category_name이 "-집" 없이 기본 단어("분식"/"냉면"/"국밥")로만 붙는
                    # 경우가 많아 그대로 매칭하면 결과가 0건이 되어 "근처 분식집"이 위치
                    # 재질문으로 빠지는 문제가 있었다(2026-08-31) — "-집" 뗀 기본형도 함께
                    # 매칭 대상에 넣는다.
                    match_terms = {specific_term}
                    if specific_term.endswith("집") and len(specific_term) > 1:
                        match_terms.add(specific_term[:-1])
                    docs = [
                        d for d in docs
                        if d.get("category_group_code") == cat_code
                        and any(t in d.get("place_name", "") or t in d.get("category_name", "") for t in match_terms)
                    ][:5]
                if docs:
                    break

        if not docs:
            return ""
        docs = [d for d in docs if "배달" not in d.get("place_name", "") and "배달" not in d.get("category_name", "")]
        if not docs:
            return ""

        # 일반 "맛집" 요청은 가벼운 한 끼를 기대하는 경우가 많은데, 뷔페는
        # 카카오 accuracy 정렬에서 평점이 높게 잡혀 상위 노출되기 쉬우면서도
        # 가격대가 확연히 다르다(1인 5~10만원대) — 사용자가 뷔페를 콕 집어
        # 요청한 게 아니면 제외한다. 필터링 후 결과가 아예 없으면(그 지역에
        # 뷔페뿐인 경우) 원래 결과를 그대로 쓴다(2026-09-12: 맛집 추천 요청에
        # 7만원대 뷔페가 추천되어 사용자가 당황한 사례).
        if specific_term is None and "뷔페" not in query and "buffet" not in query.lower():
            _non_buffet = [d for d in docs if "뷔페" not in d.get("category_name", "") and "뷔페" not in d.get("place_name", "")]
            if _non_buffet:
                docs = _non_buffet

        # 음식 비관련 키워드 검색 시 음식점·카페 결과 제외
        if not cat_code:
            _FOOD_QUERY_KW = {"맛집", "식당", "음식점", "레스토랑", "술집", "포장마차", "먹을",
                              "카페", "커피", "restaurant", "food", "cafe", "coffee"}
            q_lower = query.lower()
            is_food_query = (any(kw in q_lower for kw in _FOOD_QUERY_KW)
                             or any(ft in q_lower for ft in _FOOD_TERMS))
            if not is_food_query:
                docs = [d for d in docs if d.get("category_group_code") not in ("FD6", "CE7")]
            # 사우나/찜질방은 카카오 전용 category_group_code가 없어 키워드 검색만
            # 가능한데, 호텔 부대시설(사우나)까지 같이 잡혀서 숙박업소(AD5)가
            # 상위에 노출되는 문제가 있음 — 순수 사우나/찜질방 요청이면 숙박업소는 제외
            _WELLNESS_QUERY_KW = {"사우나", "찜질방", "sauna", "jjimjilbang"}
            if any(kw in q_lower for kw in _WELLNESS_QUERY_KW):
                docs = [d for d in docs if d.get("category_group_code") != "AD5"]
        if not docs:
            return ""

        import json as _json
        lines = []
        place_data = []
        for d in docs:
            name = d.get("place_name", "")
            addr = d.get("road_address_name") or d.get("address_name", "")
            # category_group_name은 "음식점"/"카페" 같은 대분류뿐이라 한식/중식/일식 같은
            # 실제 음식 종류를 알 수 없음 — category_name("음식점 > 한식 > 육류,고기")의
            # 대분류를 뺀 나머지 세부 분류를 보여줘서 링크를 안 눌러도 무슨 음식인지 알게 함.
            cat_name = d.get("category_name", "")
            cat_parts = [p.strip() for p in cat_name.split(">") if p.strip()]
            cat = " · ".join(cat_parts[1:3]) if len(cat_parts) > 1 else d.get("category_group_name", "")
            phone = d.get("phone", "")
            url = d.get("place_url", "").replace("http://", "https://")
            dist = d.get("distance", "")
            if dist:
                dist_int = int(dist)
                dist_str = f" — {dist_int / 1000:.1f}km" if dist_int >= 1000 else f" — {dist_int}m"
            else:
                dist_str = ""
            cat_str = f" ({cat})" if cat else ""
            labels = _LABEL_I18N.get(lang, _LABEL_I18N["en"])
            line = f"- {name}{dist_str}{cat_str}\n  {labels['addr']}: {addr}"
            if phone:
                line += f"\n  {labels['phone']}: {phone}"
            if url:
                line += f"\n  {labels['map']}: {url}"
            if d.get("y") and d.get("x"):
                from urllib.parse import quote as _url_quote
                nav_url = f"https://map.kakao.com/link/to/{_url_quote(name)},{d['y']},{d['x']}"
                line += f"\n  🗺️ [{labels['nav']}]({nav_url})"
            lines.append(line)
            if d.get("y") and d.get("x"):
                place_data.append({
                    "name": name, "addr": addr,
                    "lat": float(d["y"]), "lng": float(d["x"]),
                    "url": url, "dist": dist,
                })
        text = "\n".join(lines)
        if place_data:
            text += f"\n<!--PLACES:{_json.dumps(place_data, ensure_ascii=False)}-->"
        return text
    except Exception:
        return ""
