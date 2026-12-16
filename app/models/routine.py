import uuid
from datetime import date, time

from sqlalchemy import (
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    Time,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPk
from app.models.category import Category
from app.models.enums import RoutineStatus, RoutineType, ScheduleType, TimeOfDay


class Routine(UUIDPk, Timestamps, Base):
    __tablename__ = "routines"
    __table_args__ = (
        CheckConstraint(
            "type <> 'count' OR target_count IS NOT NULL AND target_count > 0",
            name="ck_routines_count_target",
        ),
        CheckConstraint(
            "type <> 'duration' OR target_minutes IS NOT NULL AND target_minutes > 0",
            name="ck_routines_duration_target",
        ),
        CheckConstraint(
            "type <> 'time' OR target_time IS NOT NULL", name="ck_routines_time_target"
        ),
        CheckConstraint(
            "schedule_type <> 'weekdays' OR weekdays IS NOT NULL AND cardinality(weekdays) > 0",
            name="ck_routines_weekdays_set",
        ),
        CheckConstraint(
            "schedule_type <> 'times_per_week' "
            "OR (times_per_week IS NOT NULL AND times_per_week BETWEEN 1 AND 7)",
            name="ck_routines_times_per_week_range",
        ),
    )

    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    type: Mapped[RoutineType] = mapped_column(
        Enum(RoutineType, native_enum=False, length=20, create_constraint=True, name="routine_type")
    )
    target_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    target_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    target_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    time_of_day: Mapped[TimeOfDay] = mapped_column(
        Enum(TimeOfDay, native_enum=False, length=20, create_constraint=True, name="time_of_day"),
        default=TimeOfDay.anytime,
        server_default=TimeOfDay.anytime.value,
    )
    schedule_type: Mapped[ScheduleType] = mapped_column(
        Enum(
            ScheduleType,
            native_enum=False,
            length=20,
            create_constraint=True,
            name="schedule_type",
        ),
        default=ScheduleType.daily,
        server_default=ScheduleType.daily.value,
    )
    weekdays: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger), nullable=True)
    times_per_week: Mapped[int | None] = mapped_column(Integer, nullable=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reminder_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    start_date: Mapped[date] = mapped_column(Date)
    status: Mapped[RoutineStatus] = mapped_column(
        Enum(
            RoutineStatus,
            native_enum=False,
            length=20,
            create_constraint=True,
            name="routine_status",
        ),
        default=RoutineStatus.active,
        server_default=RoutineStatus.active.value,
    )
    paused_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    category: Mapped[Category | None] = relationship(lazy="joined")
