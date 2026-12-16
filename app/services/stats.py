import calendar
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest
from app.models import Routine
from app.models.enums import RoutineStatus, RoutineType
from app.schemas.stats import (
    DayStatOut,
    HeatCell,
    OverviewOut,
    RoutineStatsOut,
    Totals,
)
from app.services.entries import load_entries
from app.services.routines import get_routine_or_404
from app.services.rules import (
    EntryView,
    RoutineRule,
    is_completed,
    is_due,
    is_late,
    paused_skip,
    rule_from_model,
    week_start_for,
)
from app.services.streaks import best_streak, current_streak

HeatStateName = Literal["completed", "late", "partial", "missed", "skipped", "not_due"]

HEATMAP_DAYS = 365
MAX_RANGE_DAYS = 366
EXTREMES_DAYS = 90


@dataclass(frozen=True)
class DayStat:
    date: date
    due: int
    completed: int
    percent: int


def _percent(completed: int, due: int) -> int:
    return round(100 * completed / due) if due else 0


def day_stats(
    rules: Mapping[uuid.UUID, RoutineRule],
    entries: Mapping[uuid.UUID, Mapping[date, EntryView]],
    start: date,
    end: date,
    week_start: int,
) -> list[DayStat]:
    """Per-day due/completed counts. History ignores status: pauses are back-filled skips, and
    `is_due` reads the unfilled days of an ongoing pause or archive as skipped already."""
    history_rules = {rid: replace(r, status=RoutineStatus.active) for rid, r in rules.items()}
    result: list[DayStat] = []
    d = start
    while d <= end:
        due = completed = 0
        for rid, rule in history_rules.items():
            routine_entries = entries.get(rid, {})
            if is_due(rule, routine_entries, d, week_start):
                due += 1
                if is_completed(rule, routine_entries.get(d)):
                    completed += 1
        result.append(DayStat(d, due, completed, _percent(completed, due)))
        d += timedelta(days=1)
    return result


def weekday_extremes(stats: list[DayStat]) -> tuple[int | None, int | None]:
    """(best, worst) weekday by completion rate, among weekdays that had something due."""
    due = [0] * 7
    completed = [0] * 7
    for s in stats:
        due[s.date.weekday()] += s.due
        completed[s.date.weekday()] += s.completed
    rated = [(wd, completed[wd] / due[wd]) for wd in range(7) if due[wd] > 0]
    if not rated:
        return None, None
    best = max(rated, key=lambda x: (x[1], -x[0]))[0]
    worst = min(rated, key=lambda x: (x[1], x[0]))[0]
    return best, worst


def heat_state(
    rule: RoutineRule,
    entry: EntryView | None,
    d: date,
    entries: Mapping[date, EntryView],
    week_start: int,
) -> HeatStateName:
    if entry is None:
        entry = paused_skip(rule, d)  # an ongoing pause or archive reads as skipped
    if entry is not None and entry.skipped:
        return "skipped"
    if is_completed(rule, entry):
        return "completed"
    if is_late(rule, entry):
        return "late"
    if entry is not None and rule.type in (RoutineType.count, RoutineType.duration):
        target = rule.target_count if rule.type == RoutineType.count else rule.target_minutes
        if target is not None and 0 < entry.value < target:
            return "partial"
    active = replace(rule, status=RoutineStatus.active)
    return "missed" if is_due(active, entries, d, week_start) else "not_due"


def _active_rules(db: Session) -> dict[uuid.UUID, RoutineRule]:
    routines = db.scalars(select(Routine).where(Routine.status != RoutineStatus.archived))
    return {r.id: rule_from_model(r) for r in routines}


def _stats_for_range(db: Session, start: date, end: date, week_start: int) -> list[DayStat]:
    rules = _active_rules(db)
    # Load from the start of the first week so times_per_week counts are right.
    entries = load_entries(db, list(rules), week_start_for(start, week_start), end)
    return day_stats(rules, entries, start, end, week_start)


def build_overview(
    db: Session, period: Literal["week", "month"], day: date, today: date, week_start: int
) -> OverviewOut:
    if day > today:
        raise BadRequest(code="invalid_date", message="You can't view stats for a future date.")
    if period == "week":
        start = week_start_for(day, week_start)
        period_end = start + timedelta(days=6)
    else:
        start = day.replace(day=1)
        period_end = day.replace(day=calendar.monthrange(day.year, day.month)[1])
    end = min(period_end, today)
    days = _stats_for_range(db, start, end, week_start)
    due = sum(s.due for s in days)
    completed = sum(s.completed for s in days)
    window = _stats_for_range(db, day - timedelta(days=EXTREMES_DAYS - 1), day, week_start)
    best, worst = weekday_extremes(window)
    return OverviewOut(
        period=period,
        start=start,
        end=end,
        days=[DayStatOut.model_validate(s) for s in days],
        totals=Totals(due=due, completed=completed, percent=_percent(completed, due)),
        best_weekday=best,
        worst_weekday=worst,
    )


def build_routine_stats(
    db: Session, routine_id: uuid.UUID, today: date, week_start: int
) -> RoutineStatsOut:
    routine = get_routine_or_404(db, routine_id)
    rule = rule_from_model(routine)
    first = min(routine.start_date, today - timedelta(days=HEATMAP_DAYS - 1))
    entries = load_entries(db, [routine.id], first, today)[routine.id]
    cells = []
    d = today - timedelta(days=HEATMAP_DAYS - 1)
    while d <= today:
        cells.append(
            HeatCell(date=d, state=heat_state(rule, entries.get(d), d, entries, week_start))
        )
        d += timedelta(days=1)
    recent = day_stats(
        {routine.id: rule},
        {routine.id: entries},
        today - timedelta(days=29),
        today,
        week_start,
    )
    due = sum(s.due for s in recent)
    return RoutineStatsOut(
        routine_id=routine.id,
        current_streak=current_streak(rule, entries, today, week_start),
        best_streak=best_streak(rule, entries, today, week_start),
        completion_rate_30d=_percent(sum(s.completed for s in recent), due),
        total_completions=sum(1 for e in entries.values() if is_completed(rule, e)),
        heatmap=cells,
    )


def build_heatmap(db: Session, start: date, end: date, week_start: int) -> list[DayStatOut]:
    if start > end:
        raise BadRequest(code="invalid_range", message="'from' must be on or before 'to'.")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise BadRequest(
            code="range_too_large", message=f"The range can be at most {MAX_RANGE_DAYS} days."
        )
    return [DayStatOut.model_validate(s) for s in _stats_for_range(db, start, end, week_start)]
