from datetime import datetime

from pydantic import BaseModel


class CompanyCreate(BaseModel):
    code: str
    name: str


class CompanyResponse(BaseModel):
    id: int
    code: str
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}
