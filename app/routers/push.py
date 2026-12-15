from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import ServiceUnavailable
from app.db.session import get_db
from app.deps import require_device
from app.models.push_subscription import PushSubscription
from app.schemas.push import PublicKeyOut, SendReportOut, SubscribeIn, UnsubscribeIn
from app.services.push import PushSender, get_push_sender, send_to_all

router = APIRouter(prefix="/push", tags=["push"], dependencies=[Depends(require_device)])

TEST_PAYLOAD = {
    "title": "Routine Tracker",
    "body": "Test notification",
    "url": "/",
    "tag": "test",
}


@router.get("/public-key", response_model=PublicKeyOut)
def public_key(settings: Settings = Depends(get_settings)) -> PublicKeyOut:
    if not settings.vapid_public_key:
        raise ServiceUnavailable(code="push_not_configured", message="Push is not configured")
    return PublicKeyOut(public_key=settings.vapid_public_key)


@router.post("/subscribe", status_code=201)
def subscribe(
    body: SubscribeIn,
    db: Session = Depends(get_db),
    user_agent: str | None = Header(default=None),
) -> Response:
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    if sub is None:
        sub = PushSubscription(endpoint=body.endpoint)
        db.add(sub)
    sub.p256dh = body.keys.p256dh
    sub.auth = body.keys.auth
    sub.user_agent = user_agent[:255] if user_agent else None
    sub.failure_count = 0
    db.commit()
    return Response(status_code=201)


@router.delete("/subscribe", status_code=204)
def unsubscribe(body: UnsubscribeIn, db: Session = Depends(get_db)) -> Response:
    db.execute(delete(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    db.commit()
    return Response(status_code=204)


@router.post("/test", response_model=SendReportOut)
def test_push(
    db: Session = Depends(get_db), sender: PushSender = Depends(get_push_sender)
) -> SendReportOut:
    report = send_to_all(db, sender, TEST_PAYLOAD)
    db.commit()
    return SendReportOut(sent=report.sent, removed=report.removed, failed=report.failed)
