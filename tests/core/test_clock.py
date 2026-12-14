from datetime import UTC, date, datetime, timedelta

from app.core.clock import FixedClock, local_today


def test_local_today_crosses_midnight_in_ist():
    clock = FixedClock(datetime(2026, 12, 13, 19, 0, tzinfo=UTC))
    assert local_today(clock, "Asia/Kolkata") == date(2026, 12, 14)


def test_fixed_clock_advance():
    clock = FixedClock(datetime(2026, 12, 14, 4, 30, tzinfo=UTC))
    clock.advance(timedelta(minutes=15))
    assert clock.now() == datetime(2026, 12, 14, 4, 45, tzinfo=UTC)
