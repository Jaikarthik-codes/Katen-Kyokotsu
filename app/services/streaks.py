"""Pure streak calculations (spec section 7). No database access.

Status is ignored: pauses are back-filled as skipped entries on resume, and until then
`entry_on` reads the unfilled days of an ongoing pause (or archive) as skipped too.
"""

from collections.abc import Mapping
from datetime import date, timedelta

from app.models.enums import ScheduleType
from app.services.rules import (
    EntryView,
    RoutineRule,
    entry_on,
    is_completed,
    is_scheduled,
    week_start_for,
)

_DONE, _NEUTRAL, _BREAK = "done", "neutral", "break"


def _day_outcome(rule: RoutineRule, entries: Mapping[date, EntryView], d: date, today: date) -> str:
    if not is_scheduled(rule, d):
        return _NEUTRAL
    entry = entry_on(rule, entries, d)
    if entry is not None and entry.skipped:
        return _NEUTRAL
    if is_completed(rule, entry):
        return _DONE
    return _NEUTRAL if d == today else _BREAK


def _week_outcome(
    rule: RoutineRule,
    entries: Mapping[date, EntryView],
    week: date,
    today: date,
    week_start: int,
) -> str:
    target = rule.times_per_week or 0
    days = [week + timedelta(days=i) for i in range(7)]
    met = sum(1 for d in days if is_completed(rule, entries.get(d))) >= target
    if met:
        return _DONE
    if week == week_start_for(today, week_start):
        return _NEUTRAL
    if any(
        (e := entry_on(rule, entries, d)) is not None and e.skipped
        for d in days
        if d >= rule.start_date
    ):
        return _NEUTRAL
    return _BREAK


def _outcomes(
    rule: RoutineRule, entries: Mapping[date, EntryView], today: date, week_start: int
) -> list[str]:
    """Outcomes per unit (day or week), oldest first, from start_date to today."""
    out: list[str] = []
    if rule.schedule_type == ScheduleType.times_per_week:
        week = week_start_for(rule.start_date, week_start)
        last = week_start_for(today, week_start)
        while week <= last:
            out.append(_week_outcome(rule, entries, week, today, week_start))
            week += timedelta(days=7)
    else:
        d = rule.start_date
        while d <= today:
            out.append(_day_outcome(rule, entries, d, today))
            d += timedelta(days=1)
    return out


def current_streak(
    rule: RoutineRule, entries: Mapping[date, EntryView], today: date, week_start: int
) -> int:
    streak = 0
    for outcome in reversed(_outcomes(rule, entries, today, week_start)):
        if outcome == _BREAK:
            break
        if outcome == _DONE:
            streak += 1
    return streak


def best_streak(
    rule: RoutineRule, entries: Mapping[date, EntryView], today: date, week_start: int
) -> int:
    best = run = 0
    for outcome in _outcomes(rule, entries, today, week_start):
        if outcome == _BREAK:
            run = 0
        elif outcome == _DONE:
            run += 1
            best = max(best, run)
    return best
