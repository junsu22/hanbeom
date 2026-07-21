"""담당자 모델 — 회사별 담당자 연락처를 DB로 관리."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Contact(Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_code: Mapped[str] = mapped_column(String(50), index=True)
    department: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    position: Mapped[str] = mapped_column(String(50), default="")
    keywords: Mapped[str] = mapped_column(Text, default="")  # 쉼표 구분
    channel_type: Mapped[str] = mapped_column(String(20), default="SLACK")  # SLACK, EMAIL, PHONE
    channel_value: Mapped[str] = mapped_column(String(200), default="")
    is_default: Mapped[bool] = mapped_column(default=False)  # 기본 담당자 여부
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
