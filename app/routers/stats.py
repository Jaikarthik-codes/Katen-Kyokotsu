import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock, local_today
from app.db.session import get_db
from app.deps import require_device
from app.schemas.stats import DayStatOut, OverviewOut, RoutineStatsOut
from app.services.app_settings import get_app_settings
from app.services.stats import build_heatmap, build_overview, build_routine_stats

router = APIRouter(prefix="/stats", tags=["stats"], dependencies=[Depends(require_device)])


@router.get("/overview", response_model=OverviewOut)
def overview(
    period: Literal["week", "month"] = "week",
    date: date | None = None,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> OverviewOut:
    settings_row = get_app_settings(db)
    today = local_today(clock, settings_row.timezone)
    return build_overview(db, period, date or today, today, settings_row.week_start)


@router.get("/routines/{routine_id}", response_model=RoutineStatsOut)
def routine_stats(
    routine_id: uuid.UUID, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> RoutineStatsOut:
    settings_row = get_app_settings(db)
    today = local_today(clock, settings_row.timezone)
    return build_routine_stats(db, routine_id, today, settings_row.week_start)


@router.get("/heatmap", response_model=list[DayStatOut])
def heatmap(
    from_: Annotated[date, Query(alias="from")],
    to: date,
    db: Session = Depends(get_db),
) -> list[DayStatOut]:
    settings_row = get_app_settings(db)
    return build_heatmap(db, from_, to, settings_row.week_start)
