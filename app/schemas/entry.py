from datetime import date, datetime, time
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import SkipReason
from app.schemas.gamification import BadgeOut

Value = Annotated[int, Field(ge=0, le=10000)]
Note = Annotated[str, Field(max_length=500)]


class EntryUpdate(BaseModel):
    done: bool | None = None
    value: Value | None = None
    logged_time: time | None = None
    skipped: bool | None = None
    skip_reason: SkipReason | None = None
    note: Note | None = None


class EntryOut(BaseModel):
    routine_id: UUID
    date: date
    done: bool
    value: int
    logged_time: time | None
    skipped: bool
    skip_reason: SkipReason | None
    note: str | None
    timer_started_at: datetime | None


class EntryWriteOut(BaseModel):
    entry: EntryOut
    completed: bool
    late: bool
    streak: int
    new_badges: list[BadgeOut] = []
