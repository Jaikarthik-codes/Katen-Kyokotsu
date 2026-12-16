import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPk
from app.models.enums import NotificationKind


class NotificationLog(UUIDPk, Timestamps, Base):
    __tablename__ = "notification_log"
    __table_args__ = (
        UniqueConstraint(
            "kind",
            "routine_id",
            "local_date",
            name="uq_notification_log_kind_routine_date",
            postgresql_nulls_not_distinct=True,
        ),
    )

    kind: Mapped[NotificationKind] = mapped_column(
        Enum(
            NotificationKind,
            native_enum=False,
            length=30,
            create_constraint=True,
            name="notification_kind",
        )
    )
    routine_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("routines.id", ondelete="CASCADE"), nullable=True
    )
    local_date: Mapped[date] = mapped_column(Date)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
