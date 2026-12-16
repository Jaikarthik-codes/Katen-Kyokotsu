from datetime import datetime, time
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Integer, SmallInteger, String, Time, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps


class AppSettings(Timestamps, Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    display_name: Mapped[str] = mapped_column(String(100), default="", server_default="")
    timezone: Mapped[str] = mapped_column(
        String(64), default="Asia/Kolkata", server_default="Asia/Kolkata"
    )
    week_start: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    theme: Mapped[str] = mapped_column(
        String(50), default="shinobi-ember", server_default="shinobi-ember"
    )
    custom_theme: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )
    daily_summary_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    reminders_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    pin_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    failed_unlocks: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
