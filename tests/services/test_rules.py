from datetime import date, time, timedelta

import pytest

from app.models.enums import RoutineStatus, RoutineType, ScheduleType
from app.services.rules import (
    EntryView,
    RoutineRule,
    completions_in_week_before,
    is_completed,
    is_due,
    is_late,
    is_scheduled,
    week_start_for,
)

MON = date(2026, 12, 14)

DEFAULTS = dict(
    type=RoutineType.check,
    target_count=None,
    target_minutes=None,
    target_time=None,
    schedule_type=ScheduleType.daily,
    weekdays=(),
    times_per_week=None,
    start_date=date(2026, 12, 1),
    status=RoutineStatus.active,
)


def rule(**kw):
    return RoutineRule(**{**DEFAULTS, **kw})


@pytest.mark.parametrize(
    "r,entry,expected",
    [
        (rule(), EntryView(MON, done=True), True),
        (rule(), EntryView(MON, done=True, skipped=True), False),
        (rule(type=RoutineType.count, target_count=8), EntryView(MON, value=7), False),
        (rule(type=RoutineType.count, target_count=8), EntryView(MON, value=8), True),
        (rule(type=RoutineType.duration, target_minutes=30), EntryView(MON, value=31), True),
        (
            rule(type=RoutineType.time, target_time=time(6)),
            EntryView(MON, logged_time=time(5, 52)),
            True,
        ),
        (
            rule(type=RoutineType.time, target_time=time(6)),
            EntryView(MON, logged_time=time(6, 1)),
            False,
        ),
        (rule(), None, False),
    ],
)
def test_is_completed(r, entry, expected):
    assert is_completed(r, entry) is expected


def test_is_late():
    r = rule(type=RoutineType.time, target_time=time(6))
    assert is_late(r, EntryView(MON, logged_time=time(6, 1))) is True
    assert is_late(r, EntryView(MON, logged_time=time(6))) is False
    assert is_late(r, EntryView(MON)) is False
    assert is_late(r, None) is False
    assert is_late(rule(), EntryView(MON, done=True)) is False


def test_weekdays_schedule():
    r = rule(schedule_type=ScheduleType.weekdays, weekdays=(0, 2, 4))
    got = [is_scheduled(r, MON + timedelta(days=i)) for i in range(7)]
    assert got == [True, False, True, False, True, False, False]


def test_not_scheduled_before_start():
    assert is_scheduled(rule(start_date=MON), MON - timedelta(days=1)) is False


def test_times_per_week_stops_being_due_after_target():
    r = rule(schedule_type=ScheduleType.times_per_week, times_per_week=2)
    entries = {
        MON: EntryView(MON, done=True),
        MON + timedelta(1): EntryView(MON + timedelta(1), done=True),
    }
    assert is_due(r, entries, MON + timedelta(1), 0) is True
    assert is_due(r, entries, MON + timedelta(2), 0) is False


def test_completions_only_count_same_week_before_d():
    r = rule(schedule_type=ScheduleType.times_per_week, times_per_week=3)
    prev_sun = MON - timedelta(1)
    entries = {
        prev_sun: EntryView(prev_sun, done=True),
        MON: EntryView(MON, done=True),
        MON + timedelta(1): EntryView(MON + timedelta(1), skipped=True),
    }
    assert completions_in_week_before(r, entries, MON + timedelta(2), 0) == 1
    assert completions_in_week_before(r, entries, MON, 0) == 0


def test_paused_and_skipped_are_not_due():
    assert is_due(rule(status=RoutineStatus.paused), {}, MON, 0) is False
    assert is_due(rule(), {MON: EntryView(MON, skipped=True)}, MON, 0) is False


def test_paused_routine_was_due_before_its_pause():
    r = rule(status=RoutineStatus.paused, paused_at=MON)
    assert is_due(r, {}, MON - timedelta(1), 0) is True
    assert is_due(r, {}, MON, 0) is False


def test_archived_routine_is_never_due():
    r = rule(status=RoutineStatus.archived, paused_at=MON)
    assert is_due(r, {}, MON - timedelta(1), 0) is False


def test_week_start_for_sunday_start():
    assert week_start_for(date(2026, 12, 16), 6) == date(2026, 12, 13)
    assert week_start_for(date(2026, 12, 13), 6) == date(2026, 12, 13)


def test_week_start_for_monday_start():
    assert week_start_for(date(2026, 12, 20), 0) == MON
