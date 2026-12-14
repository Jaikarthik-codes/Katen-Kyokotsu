import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPk
from app.models.enums import SkipReason


class Entry(UUIDPk, Timestamps, Base):
    __tablename__ = "entries"
    __table_args__ = (UniqueConstraint("routine_id", "date", name="uq_entries_routine_date"),)

    routine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("routines.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date)
    value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    logged_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    skipped: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    skip_reason: Mapped[SkipReason | None] = mapped_column(
        Enum(SkipReason, native_enum=False, length=20, create_constraint=True, name="skip_reason"),
        nullable=True,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    timer_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
