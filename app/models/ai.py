from datetime import date
from typing import Any

from sqlalchemy import JSON, Date, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPk


class AIReview(UUIDPk, Timestamps, Base):
    __tablename__ = "ai_reviews"

    period_start: Mapped[date] = mapped_column(Date, unique=True)
    period_end: Mapped[date] = mapped_column(Date)
    content: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(100))
    stats: Mapped[dict[str, Any]] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))


class AIUsage(UUIDPk, Timestamps, Base):
    __tablename__ = "ai_usage"

    local_date: Mapped[date] = mapped_column(Date, unique=True)
    calls: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
