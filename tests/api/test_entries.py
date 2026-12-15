import re
from datetime import date, time, timedelta

import pytest

from app.models import Entry, RoutineStatus, RoutineType
from app.services.entries import load_entries
from tests.factories import make_entry, make_routine

D = "2026-12-14"


def test_check_entry_round_trip(unlocked_client, db):
    r = make_routine(db)
    res = unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"done": True})
    assert res.status_code == 200 and res.json()["completed"] is True and res.json()["streak"] == 1
    again = unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"done": True}).json()
    assert (again["entry"], again["completed"], again["streak"]) == (res.json()["entry"], True, 1)


@pytest.mark.parametrize("day", ["2026-12-15", "2026-11-30"])
def test_rejects_future_and_before_start(unlocked_client, db, day):
    r = make_routine(db, start_date=date(2026, 12, 1))
    res = unlocked_client.put(f"/api/entries/{r.id}/{day}", json={"done": True})
    assert res.status_code == 400 and res.json()["error"]["code"] == "invalid_date"
    assert db.query(Entry).count() == 0


def test_wrong_field_for_type(unlocked_client, db):
    r = make_routine(db)
    res = unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"value": 3})
    assert res.status_code == 422 and res.json()["error"]["code"] == "field_not_allowed"


def test_count_value_and_range(unlocked_client, db):
    r = make_routine(db, type=RoutineType.count, target_count=8)
    res = unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"value": 8}).json()
    assert res["completed"] is True and res["entry"]["value"] == 8
    assert unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"value": 10001}).status_code == 422


def test_time_entry_late(unlocked_client, db):
    r = make_routine(db, type=RoutineType.time, target_time=time(6))
    res = unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"logged_time": "06:30:00"}).json()
    assert res["completed"] is False and res["late"] is True


def test_skip_clears_progress_and_defaults_reason(unlocked_client, db):
    r = make_routine(db, type=RoutineType.count, target_count=8)
    unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"value": 3})
    res = unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"skipped": True}).json()
    assert res["entry"]["skipped"] is True and res["entry"]["skip_reason"] == "other"
    assert res["entry"]["value"] == 0 and res["completed"] is False


def test_archived_routine_rejected(unlocked_client, db):
    r = make_routine(db, status=RoutineStatus.archived)
    res = unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"done": True})
    assert res.status_code == 409 and res.json()["error"]["code"] == "routine_archived"


def test_unknown_routine_404(unlocked_client):
    res = unlocked_client.put(
        f"/api/entries/00000000-0000-4000-8000-000000000000/{D}", json={"done": True}
    )
    assert res.status_code == 404


def test_delete_is_idempotent(unlocked_client, db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 14), done=True)
    assert unlocked_client.delete(f"/api/entries/{r.id}/{D}").status_code == 204
    assert unlocked_client.delete(f"/api/entries/{r.id}/{D}").status_code == 204
    assert db.query(Entry).count() == 0


def test_timer_start_stop(unlocked_client, db, clock):
    r = make_routine(db, type=RoutineType.duration, target_minutes=30)
    url = f"/api/entries/{r.id}/{D}/timer"
    started = unlocked_client.post(f"{url}/start")
    assert started.status_code == 200
    assert re.search(r"(Z|[+-]\d\d:\d\d)$", started.json()["entry"]["timer_started_at"])
    twice = unlocked_client.post(f"{url}/start")
    assert twice.status_code == 409 and twice.json()["error"]["code"] == "timer_running"
    clock.advance(timedelta(minutes=12, seconds=20))
    stopped = unlocked_client.post(f"{url}/stop").json()
    assert stopped["entry"]["value"] == 12 and stopped["entry"]["timer_started_at"] is None
    again = unlocked_client.post(f"{url}/stop")
    assert again.status_code == 409 and again.json()["error"]["code"] == "timer_not_running"


def test_timer_under_30_seconds_adds_nothing(unlocked_client, db, clock):
    r = make_routine(db, type=RoutineType.duration, target_minutes=30)
    url = f"/api/entries/{r.id}/{D}/timer"
    unlocked_client.post(f"{url}/start")
    clock.advance(timedelta(seconds=20))
    assert unlocked_client.post(f"{url}/stop").json()["entry"]["value"] == 0


def test_timer_adds_to_existing_value(unlocked_client, db, clock):
    r = make_routine(db, type=RoutineType.duration, target_minutes=30)
    make_entry(db, r, date(2026, 12, 14), value=10)
    url = f"/api/entries/{r.id}/{D}/timer"
    unlocked_client.post(f"{url}/start")
    clock.advance(timedelta(minutes=5))
    assert unlocked_client.post(f"{url}/stop").json()["entry"]["value"] == 15


def test_timer_only_for_duration_and_today(unlocked_client, db):
    check = make_routine(db)
    res = unlocked_client.post(f"/api/entries/{check.id}/{D}/timer/start")
    assert res.status_code == 422 and res.json()["error"]["code"] == "field_not_allowed"
    dur = make_routine(db, type=RoutineType.duration, target_minutes=30)
    res = unlocked_client.post(f"/api/entries/{dur.id}/2026-12-13/timer/start")
    assert res.status_code == 400 and res.json()["error"]["code"] == "invalid_date"


def test_skip_clears_running_timer(unlocked_client, db):
    r = make_routine(db, type=RoutineType.duration, target_minutes=30)
    unlocked_client.post(f"/api/entries/{r.id}/{D}/timer/start")
    res = unlocked_client.put(f"/api/entries/{r.id}/{D}", json={"skipped": True}).json()
    assert res["entry"]["timer_started_at"] is None


def test_load_entries(db):
    r = make_routine(db)
    other = make_routine(db, name="Other")
    make_entry(db, r, date(2026, 12, 10), done=True)
    make_entry(db, r, date(2026, 12, 20), done=True)
    got = load_entries(db, [r.id, other.id], date(2026, 12, 1), date(2026, 12, 14))
    assert set(got[r.id]) == {date(2026, 12, 10)} and got[other.id] == {}
    assert got[r.id][date(2026, 12, 10)].done is True
