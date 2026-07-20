"""LLM 인스턴스 생성 — 메인(Haiku) + 폴백(GPT-4.1-mini)."""

import logging

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel

from app.config import settings

logger = logging.getLogger(__name__)


def get_llm(temperature: float = 0, streaming: bool = False) -> BaseChatModel:
    """메인 LLM을 반환한다. OPENAI_API_KEY가 설정되어 있으면 폴백 체인을 구성한다."""
    main = ChatAnthropic(
        model="claude-haiku-4-5-20251001",
        api_key=settings.ANTHROPIC_API_KEY,
        temperature=temperature,
        streaming=streaming,
    )

    if settings.OPENAI_API_KEY:
        from langchain_openai import ChatOpenAI

        fallback = ChatOpenAI(
            model="gpt-4.1-mini",
            api_key=settings.OPENAI_API_KEY,
            temperature=temperature,
            streaming=streaming,
        )
        return main.with_fallbacks([fallback])

    return main
