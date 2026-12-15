from types import SimpleNamespace

import pytest
import requests
from pywebpush import WebPushException

from app.core.config import Settings
from app.models.push_subscription import PushSubscription
from app.services import push
from app.services.push import WebPushSender

SUB = PushSubscription(endpoint="https://push.example/abc", p256dh="k", auth="a")


def _sender() -> WebPushSender:
    return WebPushSender(Settings(vapid_private_key="priv", vapid_subject="mailto:a@b.c"))


def test_send_passes_finite_timeout(monkeypatch):
    calls = []
    monkeypatch.setattr(push, "webpush", lambda **kw: calls.append(kw))
    assert _sender().send(SUB, {"title": "t"}) == "sent"
    assert calls[0]["timeout"] == 10
    assert calls[0]["ttl"] == 3600


def test_timeout_is_failed(monkeypatch):
    def boom(**kw):
        raise requests.exceptions.Timeout()

    monkeypatch.setattr(push, "webpush", boom)
    assert _sender().send(SUB, {}) == "failed"


@pytest.mark.parametrize(("status", "expected"), [(410, "gone"), (404, "gone"), (500, "failed")])
def test_webpush_exception_status(monkeypatch, status, expected):
    def boom(**kw):
        raise WebPushException("x", response=SimpleNamespace(status_code=status))

    monkeypatch.setattr(push, "webpush", boom)
    assert _sender().send(SUB, {}) == expected
