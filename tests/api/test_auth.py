from datetime import timedelta

from sqlalchemy import select

from app.core.config import get_settings
from app.models import AppSettings, Category, DeviceSession

SETUP = {"setup_token": "test-setup-token", "pin": "246810"}


def test_status_before_setup(client):
    assert client.get("/api/auth/status").json() == {"pin_set": False, "unlocked": False}


def test_setup_rejects_wrong_token(client):
    r = client.post("/api/auth/setup", json={"setup_token": "nope", "pin": "246810"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "setup_not_allowed"


def test_setup_rejects_empty_token_even_if_configured_empty(client, app_overrides):
    app_overrides(get_settings, get_settings().model_copy(update={"setup_token": ""}))
    r = client.post("/api/auth/setup", json={"setup_token": "", "pin": "246810"})
    assert r.status_code == 403


def test_setup_rejects_short_pin(client):
    r = client.post("/api/auth/setup", json={**SETUP, "pin": "123"})
    assert r.status_code == 422


def test_setup_unlocks_device_and_seeds_categories(client, db):
    r = client.post("/api/auth/setup", json=SETUP)
    assert r.status_code == 200
    assert client.get("/api/auth/status").json() == {"pin_set": True, "unlocked": True}
    assert "rt_device" in r.cookies
    cats = db.scalars(select(Category).order_by(Category.position)).all()
    assert [(c.name, c.color, c.icon) for c in cats] == [
        ("Health", "#22C55E", "heart"),
        ("Mind", "#A78BFA", "brain"),
        ("Study", "#38BDF8", "book"),
        ("Work", "#F59E0B", "briefcase"),
    ]


def test_nothing_sensitive_is_stored_or_returned_raw(client, db):
    r = client.post("/api/auth/setup", json=SETUP)
    token = r.cookies["rt_device"]
    assert token not in r.text and "pin_hash" not in r.text
    stored = db.scalars(select(DeviceSession)).one()
    assert stored.token_hash != token
    assert db.get(AppSettings, 1).pin_hash != "246810"


def test_setup_twice_conflicts(unlocked_client):
    r = unlocked_client.post("/api/auth/setup", json={**SETUP, "pin": "999999"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_set"


def test_protected_route_requires_device(client):
    r = client.get("/api/auth/devices")
    assert r.status_code == 401 and r.json()["error"]["code"] == "locked"


def test_devices_lists_current(unlocked_client):
    r = unlocked_client.get("/api/auth/devices")
    assert r.status_code == 200
    (d,) = r.json()
    assert d["current"] is True
    assert set(d) == {"id", "label", "created_at", "last_seen_at", "current"}


def test_lock_revokes_this_device(unlocked_client):
    assert unlocked_client.post("/api/auth/lock").status_code == 204
    assert unlocked_client.get("/api/auth/status").json() == {"pin_set": True, "unlocked": False}


def test_unlock_wrong_then_right(unlocked_client):
    unlocked_client.post("/api/auth/lock")
    bad = unlocked_client.post("/api/auth/unlock", json={"pin": "000000"})
    assert bad.status_code == 401 and bad.json()["error"]["details"]["attempts_left"] == 4
    assert bad.json()["error"]["code"] == "wrong_pin"
    assert unlocked_client.post("/api/auth/unlock", json={"pin": "246810"}).status_code == 200
    assert unlocked_client.get("/api/auth/status").json()["unlocked"] is True


def test_unlock_before_setup_is_rejected(client):
    r = client.post("/api/auth/unlock", json={"pin": "246810"})
    assert r.status_code == 409


def test_five_wrong_pins_lock_for_15_minutes(unlocked_client, clock):
    unlocked_client.post("/api/auth/lock")
    for _ in range(5):
        unlocked_client.post("/api/auth/unlock", json={"pin": "000000"})
    r = unlocked_client.post("/api/auth/unlock", json={"pin": "246810"})
    assert r.status_code == 429 and r.json()["error"]["details"]["retry_after_seconds"] > 0
    assert r.json()["error"]["code"] == "too_many_attempts"
    clock.advance(timedelta(minutes=15, seconds=1))
    assert unlocked_client.post("/api/auth/unlock", json={"pin": "246810"}).status_code == 200


def test_wrong_pins_during_lockout_do_not_extend_or_bypass(unlocked_client, clock):
    unlocked_client.post("/api/auth/lock")
    for _ in range(5):
        unlocked_client.post("/api/auth/unlock", json={"pin": "000000"})
    clock.advance(timedelta(minutes=14))
    assert unlocked_client.post("/api/auth/unlock", json={"pin": "000000"}).status_code == 429
    clock.advance(timedelta(minutes=1, seconds=1))
    assert unlocked_client.post("/api/auth/unlock", json={"pin": "246810"}).status_code == 200


def test_counter_resets_after_lockout_expires(unlocked_client, clock):
    unlocked_client.post("/api/auth/lock")
    for _ in range(5):
        unlocked_client.post("/api/auth/unlock", json={"pin": "000000"})
    clock.advance(timedelta(minutes=16))
    bad = unlocked_client.post("/api/auth/unlock", json={"pin": "000000"})
    assert bad.status_code == 401 and bad.json()["error"]["details"]["attempts_left"] == 4


def test_success_resets_failed_counter(unlocked_client):
    unlocked_client.post("/api/auth/lock")
    unlocked_client.post("/api/auth/unlock", json={"pin": "000000"})
    unlocked_client.post("/api/auth/unlock", json={"pin": "246810"})
    unlocked_client.post("/api/auth/lock")
    bad = unlocked_client.post("/api/auth/unlock", json={"pin": "000000"})
    assert bad.json()["error"]["details"]["attempts_left"] == 4


def test_revoke_all_locks_every_device(unlocked_client):
    unlocked_client.post("/api/auth/revoke-all")
    assert unlocked_client.get("/api/auth/status").json()["unlocked"] is False


def test_change_pin_requires_current(unlocked_client):
    r = unlocked_client.put("/api/auth/pin", json={"current_pin": "111111", "new_pin": "135790"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "wrong_pin"
    ok = unlocked_client.put("/api/auth/pin", json={"current_pin": "246810", "new_pin": "135790"})
    assert ok.status_code == 204
    unlocked_client.post("/api/auth/lock")
    assert unlocked_client.post("/api/auth/unlock", json={"pin": "246810"}).status_code == 401
    assert unlocked_client.post("/api/auth/unlock", json={"pin": "135790"}).status_code == 200


def test_change_pin_wrong_attempts_count_toward_lockout(unlocked_client):
    for _ in range(5):
        unlocked_client.put("/api/auth/pin", json={"current_pin": "111111", "new_pin": "135790"})
    r = unlocked_client.put("/api/auth/pin", json={"current_pin": "246810", "new_pin": "135790"})
    assert r.status_code == 429


def test_session_expires_after_400_days(unlocked_client, clock):
    clock.advance(timedelta(days=401))
    assert unlocked_client.get("/api/auth/status").json()["unlocked"] is False


def test_session_valid_before_400_days(unlocked_client, clock):
    clock.advance(timedelta(days=399))
    assert unlocked_client.get("/api/auth/status").json()["unlocked"] is True


def test_last_seen_updated_at_most_every_10_minutes(unlocked_client, clock, db):
    first = db.scalars(select(DeviceSession)).one().last_seen_at
    clock.advance(timedelta(minutes=5))
    unlocked_client.get("/api/auth/status")
    assert db.scalars(select(DeviceSession)).one().last_seen_at == first
    clock.advance(timedelta(minutes=6))
    unlocked_client.get("/api/auth/status")
    assert db.scalars(select(DeviceSession)).one().last_seen_at == clock.now()


def test_cookie_attributes_in_dev(client):  # Review Focus 5
    r = client.post("/api/auth/setup", json=SETUP)
    cookie = r.headers["set-cookie"].lower()
    assert "secure" not in cookie
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "path=/" in cookie and f"max-age={400 * 86400}" in cookie


def test_cookie_secure_in_production(client, app_overrides):
    app_overrides(get_settings, get_settings().model_copy(update={"env": "production"}))
    r = client.post("/api/auth/setup", json=SETUP)
    assert "secure" in r.headers["set-cookie"].lower()


def test_docs_open_in_dev(client):
    assert client.get("/api/openapi.json").status_code == 200
    assert client.get("/api/docs").status_code == 200


def test_docs_need_device_in_production(client, app_overrides):
    app_overrides(get_settings, get_settings().model_copy(update={"env": "production"}))
    assert client.get("/api/openapi.json").status_code == 401
    assert client.get("/api/docs").status_code == 401


def _count_commits(db):
    from sqlalchemy import event

    commits = []
    event.listen(db, "after_commit", lambda session: commits.append(1))
    return commits


def test_require_device_does_not_commit_inside_throttle_window(unlocked_client, clock, db):
    commits = _count_commits(db)
    clock.advance(timedelta(minutes=5))
    assert unlocked_client.get("/api/categories").status_code == 200
    assert commits == []


def test_require_device_persists_last_seen_after_window(unlocked_client, clock, db):
    commits = _count_commits(db)
    clock.advance(timedelta(minutes=11))
    assert unlocked_client.get("/api/categories").status_code == 200
    assert commits == [1]
    assert db.scalars(select(DeviceSession)).one().last_seen_at == clock.now()
