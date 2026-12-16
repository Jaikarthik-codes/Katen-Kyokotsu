from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.core.errors import AppError
from app.models import Entry, RoutineType
from app.schemas.routine import validate_routine_fields
from tests.factories import make_category, make_entry, make_routine

WATER = {
    "name": "Drink water",
    "type": "count",
    "target_count": 8,
    "unit": "glasses",
    "time_of_day": "morning",
}


def test_create_each_type(unlocked_client):
    for body in (
        WATER,
        {"name": "Meditate", "type": "check"},
        {"name": "Read", "type": "duration", "target_minutes": 30},
        {"name": "Wake", "type": "time", "target_time": "06:00"},
    ):
        assert unlocked_client.post("/api/routines", json=body).status_code == 201


@pytest.mark.parametrize(
    "body",
    [
        {"name": "x", "type": "count"},
        {"name": "x", "type": "check", "target_minutes": 10},
        {"name": "x", "type": "check", "schedule_type": "weekdays", "weekdays": []},
        {"name": "x", "type": "check", "schedule_type": "times_per_week", "times_per_week": 8},
        {"name": "x", "type": "check", "schedule_type": "times_per_week"},
        {"name": "x", "type": "check", "weekdays": [1]},
        {"name": "x", "type": "check", "schedule_type": "weekdays", "weekdays": [1, 1]},
        {"name": "x", "type": "check", "schedule_type": "weekdays", "weekdays": [7]},
        {"name": "   ", "type": "check"},
    ],
)
def test_invalid_routines_rejected(unlocked_client, body):
    assert unlocked_client.post("/api/routines", json=body).status_code == 422


def test_validate_routine_fields_importable():
    validate_routine_fields({"type": "check"})
    with pytest.raises(AppError) as exc:
        validate_routine_fields({"type": "count"})
    assert exc.value.status_code == 422


def test_create_returns_full_shape(unlocked_client, db):
    cat = make_category(db, name="Fit")
    body = {
        "name": "  Walk ",
        "type": "check",
        "schedule_type": "weekdays",
        "weekdays": [4, 0, 2],
        "category_id": str(cat.id),
    }
    data = unlocked_client.post("/api/routines", json=body).json()
    assert data["name"] == "Walk"
    assert data["weekdays"] == [0, 2, 4]
    assert data["status"] == "active"
    assert data["icon"] == "circle"
    assert data["time_of_day"] == "anytime"
    assert data["category"]["name"] == "Fit"
    assert data["paused_at"] is None


def test_unknown_category_404(unlocked_client):
    body = {"name": "x", "type": "check", "category_id": "00000000-0000-4000-8000-000000000000"}
    res = unlocked_client.post("/api/routines", json=body)
    assert res.status_code == 404 and res.json()["error"]["code"] == "not_found"


def test_start_date_defaults_to_local_today(unlocked_client):
    assert unlocked_client.post("/api/routines", json=WATER).json()["start_date"] == "2026-12-14"


def test_requires_device(client):
    assert client.get("/api/routines").status_code == 401


def test_get_and_patch(unlocked_client, db):
    r = make_routine(db, type=RoutineType.count, target_count=8)
    assert unlocked_client.get(f"/api/routines/{r.id}").json()["name"] == "Meditate"
    res = unlocked_client.patch(
        f"/api/routines/{r.id}", json={"name": "Hydrate", "target_count": 10}
    )
    assert res.status_code == 200
    assert res.json()["name"] == "Hydrate" and res.json()["target_count"] == 10
    bad = unlocked_client.patch(f"/api/routines/{r.id}", json={"target_count": None})
    assert bad.status_code == 422


def test_get_missing_404(unlocked_client):
    res = unlocked_client.get("/api/routines/00000000-0000-4000-8000-000000000000")
    assert res.status_code == 404


def test_type_change_allowed_without_entries(unlocked_client, db):
    r = make_routine(db, type=RoutineType.count, target_count=8)
    res = unlocked_client.patch(
        f"/api/routines/{r.id}", json={"type": "check", "target_count": None}
    )
    assert res.status_code == 200 and res.json()["type"] == "check"


def test_type_locked_after_entries(unlocked_client, db):  # Review Focus 4
    r = make_routine(db, type=RoutineType.count, target_count=8)
    make_entry(db, r, date(2026, 12, 13), value=3)
    res = unlocked_client.patch(
        f"/api/routines/{r.id}", json={"type": "check", "target_count": None}
    )
    assert res.status_code == 409 and res.json()["error"]["code"] == "type_locked"
    same = unlocked_client.patch(f"/api/routines/{r.id}", json={"type": "count", "name": "Water"})
    assert same.status_code == 200


def test_delete_with_entries_conflicts(unlocked_client, db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 13), done=True)
    res = unlocked_client.delete(f"/api/routines/{r.id}")
    assert res.status_code == 409 and res.json()["error"]["code"] == "has_entries"


def test_delete_without_entries(unlocked_client, db):
    r = make_routine(db)
    assert unlocked_client.delete(f"/api/routines/{r.id}").status_code == 204
    assert unlocked_client.get(f"/api/routines/{r.id}").status_code == 404


def test_archived_hidden_by_default(unlocked_client, db):
    r = make_routine(db)
    assert unlocked_client.post(f"/api/routines/{r.id}/archive").json()["status"] == "archived"
    assert all(x["id"] != str(r.id) for x in unlocked_client.get("/api/routines").json())
    ids = [x["id"] for x in unlocked_client.get("/api/routines?status=archived").json()]
    assert ids == [str(r.id)]
    assert str(r.id) in [x["id"] for x in unlocked_client.get("/api/routines?status=all").json()]
    assert unlocked_client.post(f"/api/routines/{r.id}/unarchive").json()["status"] == "active"
    assert unlocked_client.post(f"/api/routines/{r.id}/unarchive").status_code == 409


def test_invalid_status_filter(unlocked_client):
    assert unlocked_client.get("/api/routines?status=bogus").status_code == 422


def test_pause_resume_state_errors(unlocked_client, db):
    r = make_routine(db)
    res = unlocked_client.post(f"/api/routines/{r.id}/resume")
    assert res.status_code == 409 and res.json()["error"]["code"] == "invalid_status"
    paused = unlocked_client.post(f"/api/routines/{r.id}/pause").json()
    assert paused["status"] == "paused" and paused["paused_at"] == "2026-12-14"
    res = unlocked_client.post(f"/api/routines/{r.id}/pause")
    assert res.status_code == 409 and res.json()["error"]["code"] == "invalid_status"


def test_resume_backfills_paused_days(unlocked_client, db, clock):
    r = make_routine(db, start_date=date(2026, 12, 1))
    clock.set(datetime(2026, 12, 10, 4, 30, tzinfo=UTC))
    unlocked_client.post(f"/api/routines/{r.id}/pause")
    clock.set(datetime(2026, 12, 14, 4, 30, tzinfo=UTC))
    res = unlocked_client.post(f"/api/routines/{r.id}/resume")
    assert res.json()["status"] == "active" and res.json()["paused_at"] is None
    skipped = db.scalars(select(Entry).where(Entry.routine_id == r.id, Entry.skipped)).all()
    assert sorted(e.date.day for e in skipped) == [10, 11, 12, 13]
    assert {e.skip_reason.value for e in skipped} == {"paused"}


def test_resume_backfill_respects_schedule_and_existing(unlocked_client, db, clock):
    # weekdays Mon(0)/Wed(2); paused Mon Dec 7, resumed Mon Dec 14
    r = make_routine(db, schedule_type="weekdays", weekdays=[0, 2], start_date=date(2026, 12, 1))
    clock.set(datetime(2026, 12, 7, 4, 30, tzinfo=UTC))
    unlocked_client.post(f"/api/routines/{r.id}/pause")
    make_entry(db, r, date(2026, 12, 7), done=True)
    clock.set(datetime(2026, 12, 14, 4, 30, tzinfo=UTC))
    unlocked_client.post(f"/api/routines/{r.id}/resume")
    entries = db.scalars(select(Entry).where(Entry.routine_id == r.id)).all()
    assert sorted((e.date.day, e.skipped) for e in entries) == [(7, False), (9, True)]


def test_reorder(unlocked_client, db):
    a, b = make_routine(db, name="A", position=0), make_routine(db, name="B", position=1)
    unlocked_client.put("/api/routines/order", json={"ids": [str(b.id), str(a.id)]})
    assert [x["name"] for x in unlocked_client.get("/api/routines").json()] == ["B", "A"]
    res = unlocked_client.put("/api/routines/order", json={"ids": [str(a.id)]})
    assert res.status_code == 400 and res.json()["error"]["code"] == "order_mismatch"


def test_new_routine_appended_last(unlocked_client, db):
    make_routine(db, name="A", position=3)
    data = unlocked_client.post("/api/routines", json={"name": "B", "type": "check"}).json()
    assert data["position"] == 4


def _backfilled_days(db, routine):
    rows = db.scalars(select(Entry).where(Entry.routine_id == routine.id, Entry.skipped)).all()
    assert {e.skip_reason.value for e in rows} <= {"paused"}
    return sorted(e.date.day for e in rows)


def test_pause_archive_unarchive_backfills_whole_window(unlocked_client, db, clock):
    r = make_routine(db, start_date=date(2026, 12, 1))
    clock.set(datetime(2026, 12, 10, 4, 30, tzinfo=UTC))
    unlocked_client.post(f"/api/routines/{r.id}/pause")
    clock.set(datetime(2026, 12, 12, 4, 30, tzinfo=UTC))
    archived = unlocked_client.post(f"/api/routines/{r.id}/archive").json()
    assert archived["paused_at"] == "2026-12-10"
    clock.set(datetime(2026, 12, 14, 4, 30, tzinfo=UTC))
    res = unlocked_client.post(f"/api/routines/{r.id}/unarchive").json()
    assert res["status"] == "active" and res["paused_at"] is None
    assert _backfilled_days(db, r) == [10, 11, 12, 13]


def test_archive_unarchive_backfills_archived_days(unlocked_client, db, clock):
    r = make_routine(db, start_date=date(2026, 12, 1))
    clock.set(datetime(2026, 12, 11, 4, 30, tzinfo=UTC))
    archived = unlocked_client.post(f"/api/routines/{r.id}/archive").json()
    assert archived["paused_at"] == "2026-12-11"
    clock.set(datetime(2026, 12, 14, 4, 30, tzinfo=UTC))
    unlocked_client.post(f"/api/routines/{r.id}/unarchive")
    assert _backfilled_days(db, r) == [11, 12, 13]
