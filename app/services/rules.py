"""Pure schedule and completion rules (spec section 7). No database access."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, time, timedelta

from app.models.entry import Entry
from app.models.enums import RoutineStatus, RoutineType, ScheduleType
from app.models.routine import Routine


@dataclass(frozen=True)
class RoutineRule:
    type: RoutineType
    target_count: int | None
    target_minutes: int | None
    target_time: time | None
    schedule_type: ScheduleType
    weekdays: tuple[int, ...]
    times_per_week: int | None
    start_date: date
    status: RoutineStatus


@dataclass(frozen=True)
class EntryView:
    date: date
    done: bool = False
    value: int = 0
    logged_time: time | None = None
    skipped: bool = False


def rule_from_model(r: Routine) -> RoutineRule:
    return RoutineRule(
        type=r.type,
        target_count=r.target_count,
        target_minutes=r.target_minutes,
        target_time=r.target_time,
        schedule_type=r.schedule_type,
        weekdays=tuple(r.weekdays or ()),
        times_per_week=r.times_per_week,
        start_date=r.start_date,
        status=r.status,
    )


def entry_view(e: Entry) -> EntryView:
    return EntryView(
        date=e.date,
        done=bool(e.done),
        value=e.value or 0,
        logged_time=e.logged_time,
        skipped=bool(e.skipped),
    )


def is_completed(rule: RoutineRule, entry: EntryView | None) -> bool:
    if entry is None or entry.skipped:
        return False
    match rule.type:
        case RoutineType.check:
            return entry.done
        case RoutineType.count:
            return rule.target_count is not None and entry.value >= rule.target_count
        case RoutineType.duration:
            return rule.target_minutes is not None and entry.value >= rule.target_minutes
        case RoutineType.time:
            return (
                entry.logged_time is not None
                and rule.target_time is not None
                and entry.logged_time <= rule.target_time
            )
    return False


def is_late(rule: RoutineRule, entry: EntryView | None) -> bool:
    return (
        rule.type == RoutineType.time
        and entry is not None
        and not entry.skipped
        and entry.logged_time is not None
        and rule.target_time is not None
        and entry.logged_time > rule.target_time
    )


def week_start_for(d: date, week_start: int) -> date:
    return d - timedelta(days=(d.weekday() - week_start) % 7)


def is_scheduled(rule: RoutineRule, d: date) -> bool:
    if d < rule.start_date:
        return False
    if rule.schedule_type == ScheduleType.weekdays:
        return d.weekday() in rule.weekdays
    return True


def completions_in_week_before(
    rule: RoutineRule, entries: Mapping[date, EntryView], d: date, week_start: int
) -> int:
    day = week_start_for(d, week_start)
    count = 0
    while day < d:
        if is_completed(rule, entries.get(day)):
            count += 1
        day += timedelta(days=1)
    return count


def is_due(rule: RoutineRule, entries: Mapping[date, EntryView], d: date, week_start: int) -> bool:
    if rule.status != RoutineStatus.active or not is_scheduled(rule, d):
        return False
    entry = entries.get(d)
    if entry is not None and entry.skipped:
        return False
    if rule.schedule_type == ScheduleType.times_per_week:
        target = rule.times_per_week or 0
        return completions_in_week_before(rule, entries, d, week_start) < target
    return True
