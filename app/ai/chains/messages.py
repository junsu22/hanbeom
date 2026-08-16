"""고정 응답 메시지 상수 — 톤 일관성을 위해 한 곳에서 관리."""

from app.ai.chains.location_handler import _detect_lang  # noqa: F401 — 통합 언어 감지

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
        "en": "That's outside what I can help with — it involves personal safety, medical diagnosis, or legal disputes. For those, please reach out to the right professional 🐯",
        "ko": "그 부분은 제가 도움드리기 어려워요 — 개인 안전, 의료 진단, 법적 분쟁처럼 전문가가 필요한 영역이에요. 한국 생활, 여행, 행정 정보는 얼마든지 도와드릴게요 🐯",
        "ja": "それは医療診断や法的紛争など専門家が必要な領域なので、お答えが難しいです。韓国の生活・旅行・行政情報はお気軽にどうぞ 🐯",
        "zh": "这涉及医疗诊断或法律纠纷，需要专业人士处理，我无法直接回答。韩国生活、旅行和行政问题随时可以问我 🐯",
        "th": "เรื่องนั้นเกี่ยวข้องกับการวินิจฉัยโรคหรือข้อพิพาททางกฎหมายซึ่งต้องการผู้เชี่ยวชาญ ฉันช่วยไม่ได้ แต่เรื่องชีวิตในเกาหลี ท่องเที่ยว หรือราชการ ถามได้เลย 🐯",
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
