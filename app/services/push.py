import json
import logging
from dataclasses import dataclass
from typing import Literal, Protocol
from urllib.parse import urlsplit

from fastapi import Depends
from pywebpush import WebPushException, webpush
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import ServiceUnavailable
from app.models.push_subscription import PushSubscription

logger = logging.getLogger(__name__)

PushOutcome = Literal["sent", "gone", "failed"]


class PushSender(Protocol):
    def send(self, sub: PushSubscription, payload: dict) -> PushOutcome: ...


class WebPushSender:
    def __init__(self, settings: Settings) -> None:
        self._private_key = settings.vapid_private_key
        self._subject = settings.vapid_subject

    def send(self, sub: PushSubscription, payload: dict) -> PushOutcome:
        try:
            webpush(
                subscription_info={
                    "endpoint": sub.endpoint,
                    "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                },
                data=json.dumps(payload),
                vapid_private_key=self._private_key,
                vapid_claims={"sub": self._subject},
                ttl=3600,
                timeout=10,
            )
        except WebPushException as exc:
            status = getattr(exc.response, "status_code", None)
            if status in (404, 410):
                logger.info("Push subscription gone (HTTP %s) at %s", status, _host(sub))
                return "gone"
            logger.warning(
                "Push send failed: %s (HTTP %s) at %s", type(exc).__name__, status, _host(sub)
            )
            return "failed"
        except Exception as exc:
            logger.warning("Push send failed: %s at %s", type(exc).__name__, _host(sub))
            return "failed"
        return "sent"


def _host(sub: PushSubscription) -> str | None:
    """The push service's host only: the endpoint path identifies the device."""
    return urlsplit(sub.endpoint).hostname


def get_push_sender(settings: Settings = Depends(get_settings)) -> PushSender:
    if not settings.vapid_public_key or not settings.vapid_private_key:
        raise ServiceUnavailable(code="push_not_configured", message="Push is not configured")
    return WebPushSender(settings)


@dataclass
class SendReport:
    sent: int
    removed: int
    failed: int


def send_to_all(db: Session, sender: PushSender, payload: dict) -> SendReport:
    report = SendReport(sent=0, removed=0, failed=0)
    for sub in db.scalars(select(PushSubscription)).all():
        outcome = sender.send(sub, payload)
        if outcome == "sent":
            sub.last_success_at = func.now()
            report.sent += 1
        elif outcome == "gone":
            db.delete(sub)
            report.removed += 1
        else:
            sub.failure_count = (sub.failure_count or 0) + 1
            report.failed += 1
    db.flush()
    return report
