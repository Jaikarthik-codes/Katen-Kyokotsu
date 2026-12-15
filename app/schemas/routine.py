from datetime import date, datetime, time
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.core.errors import AppError
from app.models.enums import RoutineStatus, RoutineType, ScheduleType, TimeOfDay
from app.schemas.category import CategoryOut

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Description = Annotated[str, Field(max_length=500)]
Unit = Annotated[str, Field(max_length=20)]
Icon = Annotated[str, Field(min_length=1, max_length=30)]
TargetCount = Annotated[int, Field(ge=1, le=1000)]
TargetMinutes = Annotated[int, Field(ge=1, le=1440)]
TimesPerWeek = Annotated[int, Field(ge=1, le=7)]
Weekdays = Annotated[list[Annotated[int, Field(ge=0, le=6)]], Field(max_length=7)]

_TARGET_FIELD = {
    RoutineType.count: "target_count",
    RoutineType.duration: "target_minutes",
    RoutineType.time: "target_time",
}


def _unique_sorted(v: list[int] | None) -> list[int] | None:
    if v is None:
        return None
    if len(set(v)) != len(v):
        raise ValueError("weekdays must be unique")
    return sorted(v)


def validate_routine_fields(data: dict[str, Any]) -> None:
    """Cross-field routine rules. Raises a 422 AppError (code validation_error).

    `data` holds the routine's field values (a full routine, not a partial patch).
    """
    problems: list[str] = []
    rtype = RoutineType(data["type"])
    required = _TARGET_FIELD.get(rtype)
    for field in _TARGET_FIELD.values():
        if field == required and data.get(field) is None:
            problems.append(f"{field} is required for {rtype.value} routines")
        elif field != required and data.get(field) is not None:
            problems.append(f"{field} must be empty for {rtype.value} routines")

    schedule = ScheduleType(data.get("schedule_type") or ScheduleType.daily)
    weekdays = data.get("weekdays")
    if schedule == ScheduleType.weekdays:
        if not weekdays:
            problems.append("weekdays is required for a weekdays schedule")
    elif weekdays:
        problems.append("weekdays must be empty unless the schedule is weekdays")
    tpw = data.get("times_per_week")
    if schedule == ScheduleType.times_per_week:
        if tpw is None:
            problems.append("times_per_week is required for a times_per_week schedule")
    elif tpw is not None:
        problems.append("times_per_week must be empty unless the schedule is times_per_week")

    if problems:
        raise AppError(422, "validation_error", "; ".join(problems), problems)


class RoutineIn(BaseModel):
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
    category_id: UUID | None = None
    icon: Icon = "circle"
    reminder_time: time | None = None
    start_date: date | None = None

    _weekdays = field_validator("weekdays")(_unique_sorted)


class RoutinePatch(BaseModel):
    name: Name | None = None
    description: Description | None = None
    type: RoutineType | None = None
    target_count: TargetCount | None = None
    unit: Unit | None = None
    target_minutes: TargetMinutes | None = None
    target_time: time | None = None
    time_of_day: TimeOfDay | None = None
    schedule_type: ScheduleType | None = None
    weekdays: Weekdays | None = None
    times_per_week: TimesPerWeek | None = None
    category_id: UUID | None = None
    icon: Icon | None = None
    reminder_time: time | None = None
    start_date: date | None = None

    _weekdays = field_validator("weekdays")(_unique_sorted)


class RoutineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    type: RoutineType
    target_count: int | None
    unit: str | None
    target_minutes: int | None
    target_time: time | None
    time_of_day: TimeOfDay
    schedule_type: ScheduleType
    weekdays: list[int] | None
    times_per_week: int | None
    category_id: UUID | None
    category: CategoryOut | None
    icon: str | None
    reminder_time: time | None
    start_date: date
    status: RoutineStatus
    paused_at: date | None
    position: int
    created_at: datetime


class OrderIn(BaseModel):
    ids: list[UUID]
