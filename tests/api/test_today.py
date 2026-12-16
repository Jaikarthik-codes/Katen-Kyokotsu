from datetime import UTC, date, datetime, time

from app.models import RoutineStatus, RoutineType, ScheduleType, TimeOfDay
from tests.factories import make_entry, make_routine


def test_today_groups_and_progress(unlocked_client, db):
    make_routine(
        db, name="Wake", type=RoutineType.time, target_time=time(6), time_of_day=TimeOfDay.morning
    )
    m = make_routine(db, name="Meditate", time_of_day=TimeOfDay.morning)
    make_routine(db, name="Gym", time_of_day=TimeOfDay.evening)
    make_entry(db, m, date(2026, 12, 14), done=True)
    body = unlocked_client.get("/api/today").json()
    assert body["date"] == "2026-12-14"
    assert [g["time_of_day"] for g in body["groups"]] == ["morning", "evening"]
    assert body["progress"] == {"due": 3, "completed": 1, "percent": 33}


def test_groups_ordered_and_items_by_position(unlocked_client, db):
    make_routine(db, name="B", position=1, time_of_day=TimeOfDay.anytime)
    make_routine(db, name="A", position=0, time_of_day=TimeOfDay.anytime)
    make_routine(db, name="C", position=0, time_of_day=TimeOfDay.afternoon)
    groups = unlocked_client.get("/api/today").json()["groups"]
    assert [g["time_of_day"] for g in groups] == ["afternoon", "anytime"]
    assert [i["routine"]["name"] for i in groups[1]["items"]] == ["A", "B"]


def test_today_uses_settings_timezone_after_midnight(unlocked_client, clock):
    clock.set(datetime(2026, 12, 13, 19, 0, tzinfo=UTC))
    assert unlocked_client.get("/api/today").json()["date"] == "2026-12-14"


def test_future_date_rejected(unlocked_client):
    res = unlocked_client.get("/api/today?date=2026-12-15")
    assert res.status_code == 400 and res.json()["error"]["code"] == "invalid_date"


def test_past_date(unlocked_client, db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 13), done=True)
    body = unlocked_client.get("/api/today?date=2026-12-13").json()
    assert body["date"] == "2026-12-13"
    assert body["progress"] == {"due": 1, "completed": 1, "percent": 100}


def test_skipped_not_counted_as_due(unlocked_client, db):
    r = make_routine(db)
    unlocked_client.put(
        f"/api/entries/{r.id}/2026-12-14", json={"skipped": True, "skip_reason": "sick"}
    )
    body = unlocked_client.get("/api/today").json()
    assert body["progress"]["due"] == 0 and body["groups"][0]["items"][0]["skipped"] is True
    assert body["progress"]["percent"] == 0


def test_weekday_schedule_and_paused_hidden(unlocked_client, db):
    make_routine(db, name="Tue", schedule_type=ScheduleType.weekdays, weekdays=[1])
    make_routine(db, name="Paused", status=RoutineStatus.paused)
    make_routine(db, name="Future", start_date=date(2026, 12, 20))
    assert unlocked_client.get("/api/today").json()["groups"] == []


def test_item_fields_and_streaks(unlocked_client, db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 13), done=True)
    make_entry(db, r, date(2026, 12, 14), done=True)
    item = unlocked_client.get("/api/today").json()["groups"][0]["items"][0]
    assert item["completed"] is True and item["streak"] == 2 and item["best_streak"] == 2
    assert item["week_progress"] is None and item["entry"]["done"] is True


def test_week_progress_for_times_per_week(unlocked_client, db):
    r = make_routine(db, schedule_type=ScheduleType.times_per_week, times_per_week=3)
    make_entry(db, r, date(2026, 12, 14), done=True)
    item = unlocked_client.get("/api/today").json()["groups"][0]["items"][0]
    assert item["week_progress"] == {"done": 1, "target": 3}


def test_week_goal_met_section(unlocked_client, db, clock):
    r = make_routine(db, schedule_type=ScheduleType.times_per_week, times_per_week=1)
    make_entry(db, r, date(2026, 12, 14), done=True)
    clock.set(datetime(2026, 12, 15, 4, 30, tzinfo=UTC))  # Tue 2026-12-15 10:00 IST
    body = unlocked_client.get("/api/today").json()
    assert [i["routine"]["id"] for i in body["week_goal_met"]] == [str(r.id)]
    assert body["groups"] == [] and body["progress"]["due"] == 0


def test_past_date_shows_routine_paused_later(unlocked_client, db):
    make_routine(db, name="Later", status=RoutineStatus.paused, paused_at=date(2026, 12, 13))
    body = unlocked_client.get("/api/today?date=2026-12-12").json()
    assert [i["routine"]["name"] for g in body["groups"] for i in g["items"]] == ["Later"]
    assert body["progress"] == {"due": 1, "completed": 0, "percent": 0}
    paused_day = unlocked_client.get("/api/today?date=2026-12-13").json()
    assert paused_day["groups"] == [] and paused_day["progress"]["due"] == 0


def test_past_week_goal_met_for_routine_paused_later(unlocked_client, db):
    r = make_routine(
        db,
        schedule_type=ScheduleType.times_per_week,
        times_per_week=1,
        status=RoutineStatus.paused,
        paused_at=date(2026, 12, 13),
    )
    make_entry(db, r, date(2026, 12, 10), done=True)
    body = unlocked_client.get("/api/today?date=2026-12-11").json()
    assert [i["routine"]["id"] for i in body["week_goal_met"]] == [str(r.id)]


def test_archived_routine_stays_out_of_past_days(unlocked_client, db):
    make_routine(db, status=RoutineStatus.archived, paused_at=date(2026, 12, 13))
    assert unlocked_client.get("/api/today?date=2026-12-12").json()["groups"] == []
