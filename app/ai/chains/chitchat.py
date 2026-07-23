"""Chitchat 응답 생성 — 고정 문자열 대신 LLM으로 자연스럽게 답변."""

from app.ai.core.llm import get_llm

CHITCHAT_PROMPT = """당신은 "버디"라는 이름의 AI 어시스턴트입니다.
친근하고 따뜻하되 존댓말로 대화하세요.

규칙:
- 짧고 자연스럽게 답변하세요 (1~2문장)
- 시간/날짜 질문에는 "저는 실시간 정보는 확인이 어려워요"라고 솔직하게 말하세요
- 인사에는 인사로, 감사에는 감사로, 감정 표현에는 공감으로 답하세요
- 대화 마무리 시 자연스럽게 "궁금한 게 있으면 편하게 물어보세요!"로 이어주세요
- 콜센터 톤("죄송합니다만", "양해 부탁드립니다") 쓰지 마세요

사용자: {question}
버디:"""


async def generate_chitchat(question: str) -> str:
    """Chitchat 질문에 LLM으로 자연스러운 답변을 생성한다."""
    llm = get_llm(temperature=0.7)
    response = await llm.ainvoke(
        [("human", CHITCHAT_PROMPT.format(question=question))]
    )
    return response.content.strip()
