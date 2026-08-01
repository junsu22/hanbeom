"""데모용 시드 데이터 — 앱 시작 시 테스트 회사/담당자가 없으면 자동 생성."""

import logging
import os

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import hash_password
from app.models.company import Company
from app.models.contact import Contact
from app.models.user import User

logger = logging.getLogger(__name__)


async def seed_demo_data(db: AsyncSession) -> None:
    """데모 데이터가 없으면 생성한다. SEED_DEMO_DATA=true 일 때만 실행."""
    if os.getenv("SEED_DEMO_DATA", "false").lower() != "true":
        return

    # 이미 시드 데이터가 있으면 스킵
    result = await db.execute(select(Company).where(Company.code == "demo"))
    if result.scalar_one_or_none():
        return

    logger.info("데모 시드 데이터 생성 중...")

    # 데모 회사
    company = Company(code="demo", name="한범이 데모")
    db.add(company)
    await db.flush()

    # 담당자
    contacts = [
        Contact(
            company_code="demo",
            department="운영팀",
            name="담당자",
            position="매니저",
            keywords="문의,안내,상담,예약,신청,취소,환불,비용,일정,프로그램,행사",
            channel_type="SLACK",
            channel_value="@manager",
            is_default=True,
        ),
    ]
    db.add_all(contacts)

    # 데모 유저
    demo_user = User(
        email="demo@hanbeom.ai",
        name="데모 사용자",
        password_hash=hash_password("demo1234"),
        role="admin",
        company_id=company.id,
    )
    db.add(demo_user)

    await db.commit()

    logger.info("데모 시드 데이터 생성 완료 (회사: demo, 담당자: %d명, 유저: demo@hanbeom.ai)", len(contacts))
