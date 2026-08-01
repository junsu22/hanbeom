import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

_COMPANY_CODE_RE = re.compile(r"^[a-zA-Z0-9_-]{1,50}$")


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    company_code: str

    @field_validator("company_code")
    @classmethod
    def validate_company_code(cls, v: str) -> str:
        if not _COMPANY_CODE_RE.match(v):
            raise ValueError("company_code는 영문, 숫자, -, _ 만 사용 가능 (최대 50자)")
        return v
    user_id: int | None = None
    conversation_history: list[ConversationTurn] = []
    lat: float | None = None
    lng: float | None = None
    language: str = "en"


class ChatResponse(BaseModel):
    answer: str
    sources: list[dict] = []
    intent: str = ""
