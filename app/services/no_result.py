"""미답변 질문 관리: 감지 → DB 저장 → Slack 알림."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.no_result import NoResultQuestion

NO_RESULT_KEYWORDS = [
    "찾지 못했습니다", "확인되지 않습니다",
    "등록된 문서에 없", "등록된 문서에서 찾을 수 없",
    "관련 내용이 없", "답변드리기 어렵", "정보가 없",
    "해당 내용을 찾을 수 없", "관련된 문서가 없", "답변을 드리기 어렵",
    "확인할 수 없", "문서에서 찾을 수 없", "관련 정보를 찾을 수 없",
    "등록되어 있지 않", "포함되어 있지 않", "내용이 없습니다",
    "아직 학습되지 않", "아직 등록된 문서에 없",
]


def detect_no_result(answer: str) -> bool:
    """답변에서 미답변 패턴을 감지한다."""
    return any(kw in answer for kw in NO_RESULT_KEYWORDS)


async def save_no_result(
    db: AsyncSession,
    question: str,
    company_code: str,
    intent: str = "rag",
    user_id: int | None = None,
) -> NoResultQuestion:
    """미답변 질문을 DB에 저장한다."""
    record = NoResultQuestion(
        question=question,
        company_code=company_code,
        intent=intent,
        user_id=user_id,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


async def get_no_results(
    db: AsyncSession,
    company_code: str | None = None,
    limit: int = 100,
) -> list[NoResultQuestion]:
    """미답변 질문 목록을 조회한다."""
    stmt = select(NoResultQuestion).order_by(NoResultQuestion.created_at.desc()).limit(limit)
    if company_code:
        stmt = stmt.where(NoResultQuestion.company_code == company_code)
    result = await db.execute(stmt)
    return list(result.scalars().all())
