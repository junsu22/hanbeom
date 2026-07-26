"""고정 응답 메시지 상수 — 톤 일관성을 위해 한 곳에서 관리."""

_MSGS = {
    "chitchat": {
        "en": "Hey! I'm HanBeom 🐯 Ask me anything about life in Korea — food, transport, culture, hidden spots, admin stuff. I've got you!",
        "ko": "안녕! 나는 한범이야 🐯 한국 음식, 교통, 문화, 숨은 명소, 생활 정보 뭐든지 물어봐!",
        "ja": "こんにちは！私はハンボムです 🐯 韓国の食事・交通・文化・穴場・生活情報など何でも聞いてください！",
        "zh": "你好！我是韩范 🐯 韩国美食、交通、文化、隐藏景点、生活信息，什么都可以问我！",
        "th": "สวัสดี! ฉันคือฮันบอม 🐯 ถามเรื่องอาหาร การเดินทาง วัฒนธรรม สถานที่ซ่อนเร้น หรือชีวิตในเกาหลีได้เลย!",
    },
    "out_of_scope": {
        "en": "Hmm, that's a bit outside my Korea zone! I'm best at Korean life, culture, travel, and daily tips. Try asking me something Korea-related 🐯",
        "ko": "음, 그건 제 전문 범위를 살짝 벗어났어요! 한국 생활, 문화, 여행, 일상 팁은 잘 알고 있으니 한국 관련 질문 부탁드려요 🐯",
        "ja": "うーん、それは少し私の範囲外ですね！韓国の生活・文化・旅行・日常のことは得意なので、韓国関連の質問をどうぞ 🐯",
        "zh": "嗯，这稍微超出了我的范围！我最擅长韩国生活、文化、旅行和日常小贴士，请问我韩国相关的问题吧 🐯",
        "th": "อืม นั่นนอกขอบเขตที่ฉันถนัดนิดนึง! ฉันเก่งเรื่องชีวิตในเกาหลี วัฒนธรรม การท่องเที่ยว ลองถามเรื่องเกาหลีดูนะ 🐯",
    },
    "sensitive": {
        "en": "That's a sensitive topic I'd rather not answer directly. For important personal or legal matters, it's best to consult a professional in person.",
        "ko": "민감한 주제라 직접 답변드리기 어려워요. 중요한 개인적·법적 사안은 전문가에게 직접 상담하시는 게 좋아요.",
        "ja": "それはデリケートなテーマなので直接お答えするのは難しいです。重要な個人的・法的な問題は専門家に直接ご相談ください。",
        "zh": "这是个敏感话题，不太方便直接回答。重要的个人或法律事项，建议直接咨询专业人士。",
        "th": "นั่นเป็นหัวข้อละเอียดอ่อนที่ฉันไม่สะดวกตอบโดยตรง สำหรับเรื่องส่วนตัวหรือกฎหมายที่สำคัญ ควรปรึกษาผู้เชี่ยวชาญโดยตรงนะ",
    },
    "no_result": {
        "en": "I don't have info on that yet! But feel free to ask me about Korean food, transport, etiquette, hidden spots, or admin stuff 🐯",
        "ko": "아직 그 정보는 없어요! 한국 음식, 교통, 문화, 숨은 명소, 생활 정보 등은 잘 알고 있으니 편하게 물어보세요 🐯",
        "ja": "その情報はまだないです！韓国の食事、交通、文化、穴場スポット、生活情報などは何でも聞いてください 🐯",
        "zh": "暂时没有这方面的信息！关于韩国美食、交通、文化、隐藏景点或生活小贴士，欢迎随时提问 🐯",
        "th": "ยังไม่มีข้อมูลนั้นเลย! ถามเรื่องอาหาร การเดินทาง วัฒนธรรม สถานที่ซ่อนเร้น หรือการใช้ชีวิตในเกาหลีได้เลยนะ 🐯",
    },
}

JUDGE_UNSAFE_MSG = "For this kind of question, I'd recommend double-checking with an official source or a professional — I want to make sure you get accurate info!"
JUDGE_WARNING_MSG = "\n\n---\n⚠️ Please double-check the above — for important matters, verify with an official source."


def _detect_lang(text: str) -> str:
    if any('가' <= c <= '힣' for c in text):
        return "ko"
    if any('ぁ' <= c <= 'ん' or 'ァ' <= c <= 'ン' for c in text):
        return "ja"
    if any('฀' <= c <= '๿' for c in text):
        return "th"
    if any('一' <= c <= '鿿' for c in text):
        return "zh"
    return "en"


def get_msg(key: str, question: str) -> str:
    lang = _detect_lang(question)
    return _MSGS[key].get(lang, _MSGS[key]["en"])


# 하위 호환 상수
NO_RESULT_MSG = _MSGS["no_result"]["en"]
NO_RESULT_MSG_KO = _MSGS["no_result"]["ko"]
NO_RESULT_MSG_JA = _MSGS["no_result"]["ja"]
NO_RESULT_MSG_ZH = _MSGS["no_result"]["zh"]
NO_RESULT_MSG_TH = _MSGS["no_result"]["th"]

FIXED_RESPONSES = {k: v["en"] for k, v in _MSGS.items() if k != "no_result"}
