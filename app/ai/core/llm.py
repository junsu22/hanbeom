from langchain_anthropic import ChatAnthropic

from app.config import settings


def get_llm(temperature: float = 0, streaming: bool = False) -> ChatAnthropic:
    return ChatAnthropic(
        model="claude-haiku-4-5-20251001",
        api_key=settings.ANTHROPIC_API_KEY,
        temperature=temperature,
        streaming=streaming,
    )
