from datetime import date, time, timedelta

from app.models import Badge
from app.models.enums import RoutineStatus, RoutineType
from tests.factories import make_entry, make_routine


def _put(client, routine, d, **body):
    return client.put(f"/api/entries/{routine.id}/{d}", json=body or {"done": True}).json()


def _codes(payload):
    return [b["code"] for b in payload["new_badges"]]


def test_first_completion_awarded_once(unlocked_client, db):
    r = make_routine(db)
    first = _put(unlocked_client, r, "2026-12-14", done=True)
    assert "first_completion" in _codes(first)
    badge = next(b for b in first["new_badges"] if b["code"] == "first_completion")
    assert badge["routine_id"] is None and badge["routine_name"] is None and badge["earned_at"]
    unlocked_client.put(f"/api/entries/{r.id}/2026-12-14", json={"done": False})
    again = _put(unlocked_client, r, "2026-12-14", done=True)
    assert "first_completion" not in _codes(again)


def test_no_badges_when_not_completed(unlocked_client, db):
    r = make_routine(db)
    assert _put(unlocked_client, r, "2026-12-14", done=False)["new_badges"] == []


def test_streak_3_badge(unlocked_client, db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 12), done=True)
    make_entry(db, r, date(2026, 12, 13), done=True)
    out = _put(unlocked_client, r, "2026-12-14", done=True)
    codes = _codes(out)
    assert "streak_3" in codes and "perfect_day" in codes
    streak = next(b for b in out["new_badges"] if b["code"] == "streak_3")
    assert streak["routine_id"] == str(r.id) and streak["routine_name"] == "Meditate"
    assert "streak_7" not in codes


def test_perfect_day_requires_all_due_done(unlocked_client, db):
    a = make_routine(db, name="A")
    make_routine(db, name="B")
    assert "perfect_day" not in _codes(_put(unlocked_client, a, "2026-12-14", done=True))


def test_perfect_week(unlocked_client, db):
    r = make_routine(db, start_date=date(2026, 12, 7))
    for i in range(6):
        make_entry(db, r, date(2026, 12, 7) + timedelta(days=i), done=True)
    # Sunday 2026-12-13 closes the week, which is entirely before today.
    out = _put(unlocked_client, r, "2026-12-13", done=True)
    assert "perfect_week" in _codes(out)


def test_perfect_week_not_before_week_ends(unlocked_client, db):
    r = make_routine(db, start_date=date(2026, 12, 14))
    assert "perfect_week" not in _codes(_put(unlocked_client, r, "2026-12-14", done=True))


def test_paused_routine_does_not_block_perfect_day(unlocked_client, db):
    a = make_routine(db, name="A")
    make_routine(db, name="B", status=RoutineStatus.paused, paused_at=date(2026, 12, 10))
    assert "perfect_day" in _codes(_put(unlocked_client, a, "2026-12-14", done=True))


def test_pause_mid_week_still_allows_perfect_week(unlocked_client, db):
    a = make_routine(db, name="A", start_date=date(2026, 12, 7))
    b = make_routine(db, name="B", status=RoutineStatus.paused, paused_at=date(2026, 12, 9))
    for i in range(6):
        make_entry(db, a, date(2026, 12, 7) + timedelta(days=i), done=True)
    for day in (7, 8):
        make_entry(db, b, date(2026, 12, day), done=True)
    assert "perfect_week" in _codes(_put(unlocked_client, a, "2026-12-13", done=True))


def test_completions_100(unlocked_client, db):
    r = make_routine(db, start_date=date(2026, 8, 1))
    for i in range(99):
        make_entry(db, r, date(2026, 8, 1) + timedelta(days=i), done=True)
    out = _put(unlocked_client, r, "2026-12-14", done=True)
    assert "completions_100" in _codes(out)


def test_journal_streak_7(unlocked_client):
    for i in range(6, 0, -1):
        resp = unlocked_client.put(
            f"/api/journal/{date(2026, 12, 14) - timedelta(days=i)}", json={"mood": 3}
        )
        assert resp.json()["new_badges"] == []
    last = unlocked_client.put("/api/journal/2026-12-14", json={"mood": 3}).json()
    assert _codes(last) == ["journal_streak_7"]
    again = unlocked_client.put("/api/journal/2026-12-14", json={"mood": 4}).json()
    assert again["new_badges"] == []


def test_gamification_summary(unlocked_client, db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 14), done=True)
    g = unlocked_client.get("/api/gamification").json()
    assert g["completions"] == 1 and g["xp"] == 30 and g["level"] == 1
    assert g["xp_into_level"] == 30 and g["xp_for_next_level"] == 100
    assert g["badges"] == []


def test_gamification_on_time_bonus_and_badges(unlocked_client, db):
    r = make_routine(db, type=RoutineType.time, target_time=time(7, 0))
    make_entry(db, r, date(2026, 12, 14), logged_time=time(6, 30))
    g = unlocked_client.get("/api/gamification").json()
    assert g["xp"] == 35 and g["completions"] == 1
    _put(unlocked_client, r, "2026-12-14", logged_time="06:30:00")
    badges = unlocked_client.get("/api/gamification").json()["badges"]
    assert "first_completion" in [b["code"] for b in badges]


def test_duplicate_badge_never_raises(unlocked_client, db):
    r = make_routine(db)
    db.add(Badge(code="first_completion", routine_id=None))
    db.flush()
    out = _put(unlocked_client, r, "2026-12-14", done=True)
    assert "first_completion" not in _codes(out)


def test_gamification_requires_device(client):
    assert client.get("/api/gamification").status_code == 401
