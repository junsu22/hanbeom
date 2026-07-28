from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.feedback import Feedback

router = APIRouter(prefix="/feedback", tags=["Feedback"])


class FeedbackRequest(BaseModel):
    message: str
    language: str = "en"


@router.post("")
async def submit_feedback(req: FeedbackRequest, db: AsyncSession = Depends(get_db)):
    feedback = Feedback(message=req.message.strip(), language=req.language)
    db.add(feedback)
    await db.commit()
    return {"ok": True}


@router.get("")
async def list_feedback(db: AsyncSession = Depends(get_db)):
    from sqlalchemy import select
    result = await db.execute(select(Feedback).order_by(Feedback.created_at.desc()))
    rows = result.scalars().all()
    return [{"id": r.id, "message": r.message, "language": r.language, "created_at": r.created_at.isoformat()} for r in rows]
