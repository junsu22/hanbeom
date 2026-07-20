from datetime import datetime

from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    email: EmailStr
    name: str
    company_id: int


class UserResponse(BaseModel):
    id: int
    email: str
    name: str
    company_id: int
    created_at: datetime

    model_config = {"from_attributes": True}
