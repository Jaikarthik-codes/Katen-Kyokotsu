from sqlalchemy import func, select

from app.models.push_subscription import PushSubscription
from app.services.push import get_push_sender
from tests.fakes import FakePushSender

SUB = {"endpoint": "https://push.example/abc", "keys": {"p256dh": "k", "auth": "a"}}


def test_subscribe_is_upsert(unlocked_client, db):
    assert unlocked_client.post("/api/push/subscribe", json=SUB).status_code == 201
    changed = {**SUB, "keys": {"p256dh": "k2", "auth": "a2"}}
    r = unlocked_client.post("/api/push/subscribe", json=changed)
    assert r.status_code == 201
    assert "k2" not in r.text and "a2" not in r.text
    assert db.scalar(select(func.count()).select_from(PushSubscription)) == 1
    assert db.scalar(select(PushSubscription.p256dh)) == "k2"


def test_test_push_removes_gone_subscriptions(unlocked_client, app_overrides, db):
    fake = FakePushSender({"https://push.example/abc": "gone"})
    app_overrides(get_push_sender, fake)
    unlocked_client.post("/api/push/subscribe", json=SUB)
    r = unlocked_client.post("/api/push/test")
    assert r.json() == {"sent": 0, "removed": 1, "failed": 0}
    assert db.scalar(select(func.count()).select_from(PushSubscription)) == 0


def test_send_tracks_success_and_failure(unlocked_client, app_overrides, db):
    other = {**SUB, "endpoint": "https://push.example/bad"}
    fake = FakePushSender({"https://push.example/bad": "failed"})
    app_overrides(get_push_sender, fake)
    unlocked_client.post("/api/push/subscribe", json=SUB)
    unlocked_client.post("/api/push/subscribe", json=other)
    assert unlocked_client.post("/api/push/test").json() == {"sent": 1, "removed": 0, "failed": 1}
    ok = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == SUB["endpoint"]))
    bad = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == other["endpoint"]))
    assert ok.last_success_at is not None and ok.failure_count == 0
    assert bad.failure_count == 1 and bad.last_success_at is None
    assert set(fake.sent[0][1]) == {"title", "body", "url", "tag"}


def test_unsubscribe(unlocked_client, db):
    unlocked_client.post("/api/push/subscribe", json=SUB)
    r = unlocked_client.request("DELETE", "/api/push/subscribe", json={"endpoint": SUB["endpoint"]})
    assert r.status_code == 204
    assert db.scalar(select(func.count()).select_from(PushSubscription)) == 0


def test_http_endpoint_rejected(unlocked_client):
    r = unlocked_client.post("/api/push/subscribe", json={**SUB, "endpoint": "http://x"})
    assert r.status_code == 422


def test_public_key(unlocked_client, app, monkeypatch):
    from app.core.config import Settings, get_settings

    app.dependency_overrides[get_settings] = lambda: Settings(vapid_public_key="PUB")
    assert unlocked_client.get("/api/push/public-key").json() == {"public_key": "PUB"}


def test_not_configured_returns_503(unlocked_client, app):
    from app.core.config import Settings, get_settings

    app.dependency_overrides[get_settings] = lambda: Settings(
        vapid_public_key="", vapid_private_key=""
    )
    r = unlocked_client.post("/api/push/test")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "push_not_configured"


def test_requires_device(client):
    assert client.get("/api/push/public-key").status_code == 401
