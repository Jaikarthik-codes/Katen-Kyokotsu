from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import RoutineType, ScheduleType, TimeOfDay
from app.schemas.routine import (
    Description,
    Icon,
    Name,
    TargetCount,
    TargetMinutes,
    TimesPerWeek,
    Unit,
    Weekdays,
    _unique_sorted,
)


class RoutineDraft(BaseModel):
    """A routine proposed by the model: RoutineIn minus start_date/category_id."""

    name: Name
    description: Description | None = None
    type: RoutineType
    target_count: TargetCount | None = None
    unit: Unit | None = None
    target_minutes: TargetMinutes | None = None
    target_time: time | None = None
    time_of_day: TimeOfDay = TimeOfDay.anytime
    schedule_type: ScheduleType = ScheduleType.daily
    weekdays: Weekdays | None = None
    times_per_week: TimesPerWeek | None = None
    icon: Icon = "circle"
    reminder_time: time | None = None
    category_name: str | None = Field(default=None, max_length=80)
    why: str | None = Field(default=None, max_length=300)

    _weekdays = field_validator("weekdays")(_unique_sorted)


class QuickAddIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)


class PlanIn(BaseModel):
    goal: str = Field(min_length=1, max_length=300)


class PlanOut(BaseModel):
    drafts: list[RoutineDraft]


class GenerateReviewIn(BaseModel):
    period_start: date | None = None


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    period_start: date
    period_end: date
    content: str
    model: str
    created_at: datetime
