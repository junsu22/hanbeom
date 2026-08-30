from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint
from sqlalchemy.sql import func

from app.database import Base


class StoryUnlock(Base):
    __tablename__ = "story_unlock"
    __table_args__ = (UniqueConstraint("device_id", "story_key"),)

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), nullable=False, index=True)
    story_key = Column(String(50), nullable=False)
    requested_at = Column(DateTime(timezone=True), server_default=func.now())
