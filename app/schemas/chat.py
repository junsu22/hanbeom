from pydantic import BaseModel


class ChatRequest(BaseModel):
    question: str
    company_code: str
    user_id: int | None = None
    conversation_history: list[dict] = []


class ChatResponse(BaseModel):
    answer: str
    sources: list[dict] = []
    intent: str = ""
