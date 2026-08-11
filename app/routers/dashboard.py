"""관리자 대시보드 API."""

import logging
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import cast, Date, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import verify_api_key
from app.database import get_db
from app.models.chat_log import ChatLog
from app.models.no_result import NoResultQuestion

logger = logging.getLogger(__name__)

_COMPANY_CODE_RE = re.compile(r"^[a-zA-Z0-9_-]{1,50}$")

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
    dependencies=[Depends(verify_api_key)],
)


def _check_company_code(code: str) -> str:
    if not _COMPANY_CODE_RE.match(code):
        raise HTTPException(400, "company_code는 영문, 숫자, -, _ 만 사용 가능 (최대 50자)")
    return code


@router.get("/stats")
async def get_stats(
    company_code: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """회사별 대시보드 통계."""
    company_code = _check_company_code(company_code)

    try:
        # 전체 질문 수
        total_q = await db.execute(
            select(func.count(ChatLog.id)).where(ChatLog.company_code == company_code)
        )
        total_questions = total_q.scalar() or 0

        # 미답변 수
        no_result_q = await db.execute(
            select(func.count(ChatLog.id)).where(
                ChatLog.company_code == company_code,
                ChatLog.is_no_result.is_(True),
            )
        )
        no_result_count = no_result_q.scalar() or 0

        # 미답변 비율
        no_result_rate = round((no_result_count / total_questions * 100), 1) if total_questions else 0.0

        # 오늘 질문 수 (KST 기준)
        _KST = timezone(timedelta(hours=9))
        today_start = datetime.now(_KST).replace(hour=0, minute=0, second=0, microsecond=0)
        today_q = await db.execute(
            select(func.count(ChatLog.id)).where(
                ChatLog.company_code == company_code,
                ChatLog.created_at >= today_start,
            )
        )
        today_questions = today_q.scalar() or 0
    except Exception as e:
        logger.error("stats DB 조회 실패: %s", e)
        total_questions = today_questions = no_result_count = 0
        no_result_rate = 0.0

    # 인덱싱된 문서 수 (ChromaDB)
    total_documents = 0
    try:
        from app.ai.core.vectorstore import get_vectorstore

        vs = get_vectorstore()
        results = vs.get(where={"company_code": company_code})
        if results and results.get("metadatas"):
            sources = {m.get("source") for m in results["metadatas"] if m}
            total_documents = len(sources)
    except Exception as e:
        logger.warning("문서 수 조회 실패 (company=%s): %s", company_code, e)

    return {
        "total_questions": total_questions,
        "total_documents": total_documents,
        "no_result_count": no_result_count,
        "no_result_rate": no_result_rate,
        "today_questions": today_questions,
    }


@router.get("/no-result-top")
async def get_no_result_top(
    company_code: str = Query(...),
    days: int = Query(7, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    """미답변 TOP5 질문 (최근 N일)."""
    company_code = _check_company_code(company_code)

    _KST = timezone(timedelta(hours=9))
    since = datetime.now(_KST) - timedelta(days=days)

    stmt = (
        select(
            NoResultQuestion.question,
            func.count(NoResultQuestion.id).label("count"),
        )
        .where(
            NoResultQuestion.company_code == company_code,
            NoResultQuestion.created_at >= since,
        )
        .group_by(NoResultQuestion.question)
        .order_by(func.count(NoResultQuestion.id).desc())
        .limit(5)
    )

    result = await db.execute(stmt)
    rows = result.all()

    return [{"question": row.question, "count": row.count} for row in rows]


@router.get("/traffic")
async def get_traffic(
    company_code: str = Query(...),
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
):
    """일별 트래픽 추이 (최근 N일)."""
    company_code = _check_company_code(company_code)

    _KST = timezone(timedelta(hours=9))
    since = datetime.now(_KST) - timedelta(days=days)

    stmt = (
        select(
            cast(ChatLog.created_at, Date).label("date"),
            func.count(ChatLog.id).label("count"),
        )
        .where(ChatLog.company_code == company_code, ChatLog.created_at >= since)
        .group_by(cast(ChatLog.created_at, Date))
        .order_by(cast(ChatLog.created_at, Date))
    )
    result = await db.execute(stmt)
    return [{"date": str(row.date), "count": row.count} for row in result.all()]


@router.get("/intent-distribution")
async def get_intent_distribution(
    company_code: str = Query(...),
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
):
    """인텐트별 분포 (최근 N일)."""
    company_code = _check_company_code(company_code)

    _KST = timezone(timedelta(hours=9))
    since = datetime.now(_KST) - timedelta(days=days)

    stmt = (
        select(
            ChatLog.intent,
            func.count(ChatLog.id).label("count"),
        )
        .where(ChatLog.company_code == company_code, ChatLog.created_at >= since)
        .group_by(ChatLog.intent)
        .order_by(func.count(ChatLog.id).desc())
    )
    result = await db.execute(stmt)
    return [{"intent": row.intent, "count": row.count} for row in result.all()]


@router.get("/hourly")
async def get_hourly(
    company_code: str = Query(...),
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
):
    """시간대별 사용 패턴 (최근 N일, KST)."""
    company_code = _check_company_code(company_code)

    _KST = timezone(timedelta(hours=9))
    since = datetime.now(_KST) - timedelta(days=days)

    stmt = (
        select(
            func.extract("hour", ChatLog.created_at).label("hour"),
            func.count(ChatLog.id).label("count"),
        )
        .where(ChatLog.company_code == company_code, ChatLog.created_at >= since)
        .group_by(func.extract("hour", ChatLog.created_at))
        .order_by(func.extract("hour", ChatLog.created_at))
    )
    result = await db.execute(stmt)
    return [{"hour": int(row.hour), "count": row.count} for row in result.all()]
