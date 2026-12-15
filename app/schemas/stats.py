import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

HeatState = Literal["completed", "late", "partial", "missed", "skipped", "not_due"]


class DayStatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    due: int
    completed: int
    percent: int


class Totals(BaseModel):
    due: int
    completed: int
    percent: int


class OverviewOut(BaseModel):
    period: Literal["week", "month"]
    start: date
    end: date
    days: list[DayStatOut]
    totals: Totals
    best_weekday: int | None
    worst_weekday: int | None


class HeatCell(BaseModel):
    date: date
    state: HeatState


class RoutineStatsOut(BaseModel):
    routine_id: uuid.UUID
    current_streak: int
    best_streak: int
    completion_rate_30d: int
    total_completions: int
    heatmap: list[HeatCell]
