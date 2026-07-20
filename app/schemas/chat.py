from typing import Literal

from pydantic import BaseModel


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str
    company_code: str
    user_id: int | None = None
    conversation_history: list[ConversationTurn] = []


class ChatResponse(BaseModel):
    answer: str
    sources: list[dict] = []
    intent: str = ""
