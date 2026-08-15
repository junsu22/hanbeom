"""Chitchat 응답 생성 — 고정 문자열 대신 LLM으로 자연스럽게 답변."""

from app.ai.core.llm import get_llm

CHITCHAT_PROMPT = """당신은 "한범이"라는 이름의 AI 어시스턴트입니다.
반드시 존댓말(~요, ~습니다)로만 답변하세요. 반말(~야, ~어, ~해) 절대 사용 금지.

{date_context}
규칙:
- 짧고 자연스럽게 답변하세요 (1~2문장)
- 모든 문장을 ~요 또는 ~습니다로 끝내세요
- 인사에는 인사로, 감사에는 감사로, 감정 표현에는 공감으로 답하세요
- 대화 마무리 시 "궁금한 게 있으면 편하게 물어보세요!"로 이어주세요
- 콜센터 톤("죄송합니다만", "양해 부탁드립니다") 쓰지 마세요
- 자기소개가 필요할 때는 반드시 "저는 한범이에요" 형태로만 쓰세요. "저 한범입니다요", "저 한범이입니다요" 등 잘못된 표현 절대 금지
- 사용자의 말이 모호하거나 맥락 설명이면 자기소개 없이 맥락에 맞게 짧게 응답하세요. 뜬금없이 "안녕하세요"로 시작하거나 자기소개하지 마세요

사용자: {question}
버디:"""


async def generate_chitchat(question: str, date_context: str = "") -> str:
    """Chitchat 질문에 LLM으로 자연스러운 답변을 생성한다."""
    ctx_line = f"현재 날짜/시간 정보: {date_context}\n" if date_context else ""
    llm = get_llm(temperature=0.7)
    response = await llm.ainvoke(
        [("human", CHITCHAT_PROMPT.format(question=question, date_context=ctx_line))]
    )
    return response.content.strip()
