"""담당자 관리 API — 관리자가 담당자를 CRUD할 수 있는 엔드포인트."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import verify_api_key
from app.database import get_db
from app.services.contacts import create_contact, delete_contact, get_contacts

router = APIRouter(
    prefix="/contacts",
    tags=["Contacts"],
    dependencies=[Depends(verify_api_key)],
)


class ContactCreate(BaseModel):
    company_code: str
    department: str
    name: str
    position: str = ""
    keywords: str = ""  # 쉼표 구분
    channel_type: str = "SLACK"
    channel_value: str = ""
    is_default: bool = False


class ContactResponse(BaseModel):
    id: int
    company_code: str
    department: str
    name: str
    position: str
    keywords: str
    channel_type: str
    channel_value: str
    is_default: bool


@router.get("/{company_code}", response_model=list[ContactResponse])
async def list_contacts(company_code: str):
    """회사별 담당자 목록 조회."""
    contacts = await get_contacts(company_code)
    return contacts


@router.post("", response_model=ContactResponse)
async def add_contact(body: ContactCreate, db: AsyncSession = Depends(get_db)):
    """담당자 추가."""
    contact = await create_contact(
        db=db,
        company_code=body.company_code,
        department=body.department,
        name=body.name,
        position=body.position,
        keywords=body.keywords,
        channel_type=body.channel_type,
        channel_value=body.channel_value,
        is_default=body.is_default,
    )
    return contact


@router.delete("/{contact_id}")
async def remove_contact(contact_id: int, db: AsyncSession = Depends(get_db)):
    """담당자 삭제."""
    deleted = await delete_contact(db, contact_id)
    if not deleted:
        return {"ok": False, "message": "담당자를 찾을 수 없습니다."}
    return {"ok": True}
