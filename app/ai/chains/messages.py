"""고정 응답 메시지 상수 — 톤 일관성을 위해 한 곳에서 관리."""

FIXED_RESPONSES = {
    "chitchat": "Hey! I'm HanBeom 🐯 Ask me anything about life in Korea — food, transport, culture, hidden spots, admin stuff. I've got you!",
    "out_of_scope": "Hmm, that's a bit outside my Korea zone! I'm best at Korean life, culture, travel, and daily tips. Try asking me something Korea-related 🐯",
    "sensitive": "That's a sensitive topic I'd rather not answer directly. For important personal or legal matters, it's best to consult a professional in person.",
}

NO_RESULT_MSG = "I don't have info on that yet! But feel free to ask me about Korean food, transport, etiquette, hidden spots, or admin stuff 🐯"
JUDGE_UNSAFE_MSG = "For this kind of question, I'd recommend double-checking with an official source or a professional — I want to make sure you get accurate info!"
JUDGE_WARNING_MSG = "\n\n---\n⚠️ Please double-check the above — for important matters, verify with an official source."
