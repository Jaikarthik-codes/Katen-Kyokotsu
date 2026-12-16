from datetime import date

from pydantic import BaseModel

from app.models.enums import TimeOfDay
from app.schemas.entry import EntryOut
from app.schemas.routine import RoutineOut


class WeekProgress(BaseModel):
    done: int
    target: int


class TodayItem(BaseModel):
    routine: RoutineOut
    entry: EntryOut | None
    completed: bool
    late: bool
    skipped: bool
    streak: int
    best_streak: int
    week_progress: WeekProgress | None


class TodayGroup(BaseModel):
    time_of_day: TimeOfDay
    items: list[TodayItem]


class TodayProgress(BaseModel):
    due: int
    completed: int
    percent: int


class TodayOut(BaseModel):
    date: date
    progress: TodayProgress
    groups: list[TodayGroup]
    week_goal_met: list[TodayItem]
