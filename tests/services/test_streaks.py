from datetime import date, timedelta

from app.models.enums import RoutineStatus, RoutineType, ScheduleType
from app.services.rules import EntryView, RoutineRule
from app.services.streaks import best_streak, current_streak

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


def done_days(*ds):
    return {d: EntryView(d, done=True) for d in ds}


def days_back(n):
    return [MON - timedelta(days=i) for i in range(n)]


def test_five_day_streak():
    assert current_streak(rule(), done_days(*days_back(5)), MON, 0) == 5


def test_today_not_done_does_not_break():
    assert current_streak(rule(), done_days(*days_back(6)[1:]), MON, 0) == 5


def test_gap_breaks():
    assert current_streak(rule(), done_days(MON, MON - timedelta(2)), MON, 0) == 1


def test_skip_is_neutral():
    e = done_days(MON, MON - timedelta(2))
    e[MON - timedelta(1)] = EntryView(MON - timedelta(1), skipped=True)
    assert current_streak(rule(), e, MON, 0) == 2


def test_weekdays_ignore_off_days():
    r = rule(schedule_type=ScheduleType.weekdays, weekdays=(0, 2, 4))  # Mon/Wed/Fri
    assert current_streak(r, done_days(MON, date(2026, 12, 11), date(2026, 12, 9)), MON, 0) == 3


def test_best_streak_finds_longest_run():
    e = done_days(*[date(2026, 12, d) for d in (1, 2, 3, 4, 6, 7)])
    assert best_streak(rule(), e, MON, 0) == 4


def test_streak_stops_at_start_date():
    r = rule(start_date=date(2026, 12, 12))
    assert current_streak(r, done_days(*days_back(10)), MON, 0) == 3


def test_no_entries_is_zero():
    assert current_streak(rule(), {}, MON, 0) == 0
    assert best_streak(rule(), {}, MON, 0) == 0


def test_paused_history_still_counts():
    r = rule(status=RoutineStatus.paused)
    assert current_streak(r, done_days(*days_back(3)), MON, 0) == 3


def weekly_rule():
    return rule(
        schedule_type=ScheduleType.times_per_week,
        times_per_week=2,
        start_date=date(2026, 11, 23),
    )


def test_weekly_streak_counts_weeks():
    e = done_days(
        date(2026, 11, 23),
        date(2026, 11, 24),
        date(2026, 11, 30),
        date(2026, 12, 2),
        date(2026, 12, 7),
        date(2026, 12, 9),
    )
    assert current_streak(weekly_rule(), e, MON, 0) == 3  # current week in progress is neutral


def test_weekly_current_week_met_counts():
    e = done_days(date(2026, 12, 7), date(2026, 12, 9), MON, date(2026, 12, 15))
    assert current_streak(weekly_rule(), e, date(2026, 12, 15), 0) == 2


def test_weekly_missed_week_breaks():
    e = done_days(date(2026, 11, 23), date(2026, 11, 24), date(2026, 12, 7), date(2026, 12, 9))
    assert current_streak(weekly_rule(), e, MON, 0) == 1


def test_weekly_missed_week_with_skip_is_neutral():
    e = done_days(date(2026, 11, 23), date(2026, 11, 24), date(2026, 12, 7), date(2026, 12, 9))
    e[date(2026, 12, 1)] = EntryView(date(2026, 12, 1), skipped=True)
    assert current_streak(weekly_rule(), e, MON, 0) == 2


def test_weekly_best_streak():
    e = done_days(
        date(2026, 11, 23),
        date(2026, 11, 24),
        date(2026, 11, 30),
        date(2026, 12, 2),
        date(2026, 12, 9),
    )
    assert best_streak(weekly_rule(), e, MON, 0) == 2


def test_pause_does_not_break_the_streak():
    # Done Dec 1-9, paused since Dec 10: Dec 10-14 read as skipped, like the back-fill on resume.
    e = done_days(*[date(2026, 12, d) for d in range(1, 10)])
    for status in (RoutineStatus.paused, RoutineStatus.archived):
        r = rule(status=status, paused_at=date(2026, 12, 10))
        assert current_streak(r, e, MON, 0) == 9
        assert best_streak(r, e, MON, 0) == 9


def test_weekly_pause_makes_the_week_neutral():
    r = rule(
        schedule_type=ScheduleType.times_per_week,
        times_per_week=2,
        start_date=date(2026, 11, 23),
        status=RoutineStatus.paused,
        paused_at=date(2026, 12, 9),
    )
    # Weeks of Nov 23 and Nov 30 met; the week of Dec 7 had one completion, then the pause.
    e = done_days(
        date(2026, 11, 23),
        date(2026, 11, 24),
        date(2026, 11, 30),
        date(2026, 12, 2),
        date(2026, 12, 7),
    )
    assert current_streak(r, e, MON, 0) == 2
