"""회사별 담당자 연결 — 미답변/범위 밖 질문 시 적절한 담당자를 안내한다.

담당자 정보는 DB(contacts 테이블)에서 관리.
관리자 API로 담당자 CRUD 가능.
"""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session
from app.models.contact import Contact

logger = logging.getLogger(__name__)


async def get_contacts(company_code: str) -> list[Contact]:
    """회사의 전체 담당자 목록을 반환한다."""
    async with async_session() as db:
        stmt = select(Contact).where(Contact.company_code == company_code)
        result = await db.execute(stmt)
        return list(result.scalars().all())


async def get_default_contact(company_code: str) -> Contact | None:
    """기본 담당자를 반환한다."""
    async with async_session() as db:
        stmt = (
            select(Contact)
            .where(Contact.company_code == company_code, Contact.is_default == True)
            .limit(1)
        )
        result = await db.execute(stmt)
        contact = result.scalar_one_or_none()
        if contact:
            return contact
        # is_default가 없으면 첫 번째 담당자
        stmt = select(Contact).where(Contact.company_code == company_code).limit(1)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()


async def find_contact_by_keyword(company_code: str, question: str) -> Contact | None:
    """질문에 매칭되는 담당자를 키워드 기반으로 찾는다."""
    contacts = await get_contacts(company_code)
    for contact in contacts:
        keywords = [kw.strip() for kw in (contact.keywords or "").split(",") if kw.strip()]
        if any(kw in question for kw in keywords):
            return contact
    return None


async def format_contact_for_prompt(company_code: str) -> str:
    """시스템 프롬프트에 주입할 담당자 정보 텍스트를 생성한다."""
    contacts = await get_contacts(company_code)
    if not contacts:
        return ""

    lines = ["## 담당자 안내 (답변할 수 없는 질문 시 안내용)"]
    for c in contacts:
        lines.append(f"- {c.department} {c.name} {c.position} ({c.channel_type}: {c.channel_value})")
        if c.keywords:
            lines.append(f"  담당 영역: {c.keywords}")
    return "\n".join(lines)


def format_contact_message(contact: Contact | None) -> str:
    """슬랙/채팅에 표시할 담당자 안내 메시지를 생성한다."""
    if not contact:
        return ""

    header = f"**{contact.department} {contact.name} {contact.position}**"
    channel_lines = []
    if contact.channel_type == "SLACK":
        channel_lines.append(f"  - Slack: {contact.channel_value}")
    elif contact.channel_type == "EMAIL":
        channel_lines.append(f"  - 이메일: {contact.channel_value}")
    elif contact.channel_type == "PHONE":
        channel_lines.append(f"  - 전화: {contact.channel_value}")

    return f"\n\n📋 이 분께 문의해보세요!\n{header}\n" + "\n".join(channel_lines)


async def create_contact(
    db: AsyncSession,
    company_code: str,
    department: str,
    name: str,
    position: str = "",
    keywords: str = "",
    channel_type: str = "SLACK",
    channel_value: str = "",
    is_default: bool = False,
) -> Contact:
    """담당자를 추가한다."""
    contact = Contact(
        company_code=company_code,
        department=department,
        name=name,
        position=position,
        keywords=keywords,
        channel_type=channel_type,
        channel_value=channel_value,
        is_default=is_default,
    )
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return contact


async def delete_contact(db: AsyncSession, contact_id: int) -> bool:
    """담당자를 삭제한다."""
    stmt = select(Contact).where(Contact.id == contact_id)
    result = await db.execute(stmt)
    contact = result.scalar_one_or_none()
    if not contact:
        return False
    await db.delete(contact)
    await db.commit()
    return True
