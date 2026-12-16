from datetime import date, time, timedelta
from uuid import uuid4

from app.models.enums import RoutineStatus, RoutineType
from app.services.rules import EntryView
from app.services.stats import DayStat, day_stats, heat_state, weekday_extremes
from tests.services.test_rules import MON, rule

A, B = uuid4(), uuid4()
PAUSED = date(2026, 12, 10)


def test_day_stats_counts_due_and_completed():
    rules = {A: rule(), B: rule(type=RoutineType.count, target_count=2)}
    entries = {A: {MON: EntryView(MON, done=True)}, B: {MON: EntryView(MON, value=1)}}
    assert day_stats(rules, entries, MON, MON, 0) == [DayStat(MON, due=2, completed=1, percent=50)]


def test_day_stats_skips_are_not_due_and_empty_day_is_zero():
    rules = {A: rule()}
    entries = {A: {MON: EntryView(MON, skipped=True)}}
    assert day_stats(rules, entries, MON, MON, 0) == [DayStat(MON, due=0, completed=0, percent=0)]


def test_weekday_extremes_ignores_days_without_due():
    stats = [
        DayStat(MON, due=2, completed=2, percent=100),
        DayStat(MON + timedelta(days=1), due=2, completed=0, percent=0),
        DayStat(MON + timedelta(days=2), due=0, completed=0, percent=0),
    ]
    assert weekday_extremes(stats) == (0, 1)


def test_weekday_extremes_empty():
    assert weekday_extremes([]) == (None, None)


def test_partial_and_late_states():
    count = rule(type=RoutineType.count, target_count=8)
    assert heat_state(count, EntryView(MON, value=3), MON, {}, 0) == "partial"
    timed = rule(type=RoutineType.time, target_time=time(6))
    assert heat_state(timed, EntryView(MON, logged_time=time(7)), MON, {}, 0) == "late"


def test_other_states():
    r = rule()
    assert heat_state(r, EntryView(MON, done=True), MON, {}, 0) == "completed"
    assert heat_state(r, EntryView(MON, skipped=True), MON, {}, 0) == "skipped"
    assert heat_state(r, None, MON, {}, 0) == "missed"
    assert heat_state(r, None, date(2026, 11, 1), {}, 0) == "not_due"


def test_day_stats_unfilled_paused_days_are_not_due():
    # Done Dec 8-9, paused since Dec 10: Dec 10-14 are what resume will back-fill as skipped.
    r = rule(status=RoutineStatus.paused, paused_at=PAUSED)
    done = {d: EntryView(d, done=True) for d in (date(2026, 12, 8), date(2026, 12, 9))}
    stats = day_stats({A: r}, {A: done}, date(2026, 12, 8), MON, 0)
    assert [(s.due, s.completed) for s in stats] == [(1, 1), (1, 1)] + [(0, 0)] * 5


def test_day_stats_paused_day_with_an_entry_still_counts():
    r = rule(status=RoutineStatus.archived, paused_at=PAUSED)
    entries = {A: {MON: EntryView(MON, done=True)}}
    assert day_stats({A: r}, entries, MON, MON, 0) == [
        DayStat(MON, due=1, completed=1, percent=100)
    ]


def test_paused_and_archived_stretches_show_skipped():
    for status in (RoutineStatus.paused, RoutineStatus.archived):
        r = rule(status=status, paused_at=PAUSED)
        assert heat_state(r, None, PAUSED, {}, 0) == "skipped"
        assert heat_state(r, None, MON, {}, 0) == "skipped"
        assert heat_state(r, None, PAUSED - timedelta(days=1), {}, 0) == "missed"
        assert heat_state(r, EntryView(MON, done=True), MON, {}, 0) == "completed"
