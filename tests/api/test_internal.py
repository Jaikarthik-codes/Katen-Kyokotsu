import logging
from datetime import time

from app.core.config import Settings, get_settings
from app.routers.internal import get_optional_push_sender
from app.services.push import PushSender
from tests.factories import make_push_subscription, make_routine
from tests.fakes import FakePushSender

AUTH = {"Authorization": "Bearer test-cron-secret"}


def test_tick_requires_secret(client):
    assert client.post("/api/internal/tick").status_code == 401
    r = client.post("/api/internal/tick", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"


def test_tick_not_configured(client, app_overrides):
    app_overrides(get_settings, Settings(_env_file=None, cron_secret=""))
    r = client.post("/api/internal/tick", headers=AUTH)
    assert r.status_code == 503 and r.json()["error"]["code"] == "cron_not_configured"


def test_tick_get_and_post_work_without_push_or_ai(client, db):
    make_routine(db, reminder_time=time(9, 45))
    make_push_subscription(db)
    for call in (client.get, client.post):
        r = call("/api/internal/tick", headers=AUTH)
        assert r.status_code == 200
        assert r.json() == {"reminders": 0, "summary": False, "review": False}


def test_tick_sends_with_configured_sender(client, db, app_overrides):
    make_routine(db, reminder_time=time(9, 45))
    make_push_subscription(db)
    fake: PushSender = FakePushSender()
    app_overrides(get_optional_push_sender, fake)
    r = client.get("/api/internal/tick", headers=AUTH)
    assert r.json()["reminders"] == 1 and len(fake.sent) == 1
    assert client.get("/api/internal/tick", headers=AUTH).json()["reminders"] == 0


def test_tick_report_is_logged(client, db, app_overrides, caplog):
    make_routine(db, reminder_time=time(9, 45))
    make_push_subscription(db)
    app_overrides(get_optional_push_sender, FakePushSender())
    with caplog.at_level(logging.INFO, logger="app"):
        client.post("/api/internal/tick", headers=AUTH)
    assert any(
        r.levelno == logging.INFO and "reminders=1" in r.getMessage() for r in caplog.records
    )
