from datetime import date

from app.models import RoutineStatus
from tests.factories import make_entry, make_routine


def _done_dec_1_to_9_then(db, status: RoutineStatus):
    """A daily routine done Dec 1-9 and paused (or archived) on Dec 10; today is Dec 14."""
    r = make_routine(db, status=status, paused_at=date(2026, 12, 10))
    for day in range(1, 10):
        make_entry(db, r, date(2026, 12, day), done=True)
    return r


def test_overview_week(unlocked_client, db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 14), done=True)
    body = unlocked_client.get("/api/stats/overview?period=week").json()
    assert body["start"] == "2026-12-14" and body["end"] == "2026-12-14"
    assert body["totals"]["percent"] == 100


def test_overview_month_ends_at_today(unlocked_client, db):
    make_routine(db)
    body = unlocked_client.get("/api/stats/overview?period=month").json()
    assert body["start"] == "2026-12-01" and body["end"] == "2026-12-14"
    assert len(body["days"]) == 14 and body["totals"]["due"] == 14


def test_overview_excludes_archived_and_rejects_future(unlocked_client, db):
    from app.models import RoutineStatus

    make_routine(db, status=RoutineStatus.archived)
    body = unlocked_client.get("/api/stats/overview?period=week").json()
    assert body["totals"] == {"due": 0, "completed": 0, "percent": 0}
    res = unlocked_client.get("/api/stats/overview?period=week&date=2026-12-15")
    assert res.status_code == 400 and res.json()["error"]["code"] == "invalid_date"


def test_routine_detail_has_365_cells(unlocked_client, db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 14), done=True)
    body = unlocked_client.get(f"/api/stats/routines/{r.id}").json()
    assert len(body["heatmap"]) == 365
    assert body["heatmap"][-1] == {"date": "2026-12-14", "state": "completed"}
    assert body["current_streak"] == 1 and body["total_completions"] == 1


def test_routine_detail_not_found(unlocked_client):
    res = unlocked_client.get("/api/stats/routines/00000000-0000-4000-8000-000000000000")
    assert res.status_code == 404


def test_heatmap(unlocked_client, db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 14), done=True)
    body = unlocked_client.get("/api/stats/heatmap?from=2026-12-13&to=2026-12-14").json()
    assert [d["date"] for d in body] == ["2026-12-13", "2026-12-14"]
    assert body[1] == {"date": "2026-12-14", "due": 1, "completed": 1, "percent": 100}


def test_heatmap_range_limit(unlocked_client):
    assert (
        unlocked_client.get("/api/stats/heatmap?from=2025-01-01&to=2026-12-14").status_code == 400
    )


def test_heatmap_invalid_range(unlocked_client):
    res = unlocked_client.get("/api/stats/heatmap?from=2026-12-14&to=2026-12-01")
    assert res.status_code == 400 and res.json()["error"]["code"] == "invalid_range"


def test_routine_stats_treat_paused_and_archived_days_as_skipped(unlocked_client, db):
    for status in (RoutineStatus.paused, RoutineStatus.archived):
        r = _done_dec_1_to_9_then(db, status)
        body = unlocked_client.get(f"/api/stats/routines/{r.id}").json()
        assert body["current_streak"] == 9 and body["best_streak"] == 9
        assert body["completion_rate_30d"] == 100
        assert [c["state"] for c in body["heatmap"][-6:]] == ["completed"] + ["skipped"] * 5


def test_overview_and_heatmap_do_not_count_paused_days(unlocked_client, db):
    _done_dec_1_to_9_then(db, RoutineStatus.paused)
    body = unlocked_client.get("/api/stats/overview?period=month").json()
    assert body["totals"] == {"due": 9, "completed": 9, "percent": 100}
    days = unlocked_client.get("/api/stats/heatmap?from=2026-12-09&to=2026-12-14").json()
    assert [d["due"] for d in days] == [1, 0, 0, 0, 0, 0]
