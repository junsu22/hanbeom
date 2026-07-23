"""데모용 시드 데이터 — 앱 시작 시 테스트 회사/담당자가 없으면 자동 생성."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import hash_password
from app.models.company import Company
from app.models.contact import Contact
from app.models.user import User

logger = logging.getLogger(__name__)


async def seed_demo_data(db: AsyncSession) -> None:
    """데모 데이터가 없으면 생성한다."""

    # 이미 시드 데이터가 있으면 스킵
    result = await db.execute(select(Company).where(Company.code == "demo"))
    if result.scalar_one_or_none():
        return

    logger.info("데모 시드 데이터 생성 중...")

    # 데모 회사
    company = Company(code="demo", name="위드버디 데모 회사")
    db.add(company)
    await db.flush()

    # 담당자
    contacts = [
        Contact(
            company_code="demo",
            department="경영지원팀",
            name="김지수",
            position="매니저",
            keywords="인사,연차,휴가,급여,복리후생,근태,채용,총무,경비,법인카드,계약,사내 규정,온보딩,수습",
            channel_type="SLACK",
            channel_value="@jisoo.kim",
            is_default=True,
        ),
        Contact(
            company_code="demo",
            department="IT팀",
            name="박민준",
            position="담당자",
            keywords="노트북,모니터,IT 장비,계정,MFA,VPN,소프트웨어,비밀번호,보안,프린터,화면 잠금",
            channel_type="SLACK",
            channel_value="@minjun.park",
            is_default=False,
        ),
    ]
    db.add_all(contacts)

    # 데모 유저
    demo_user = User(
        email="demo@withbuddy.com",
        name="데모 사용자",
        password_hash=hash_password("demo1234"),
        role="admin",
        company_id=company.id,
    )
    db.add(demo_user)

    await db.commit()

    logger.info("데모 시드 데이터 생성 완료 (회사: demo, 담당자: %d명, 유저: demo@withbuddy.com)", len(contacts))
