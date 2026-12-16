import hmac
import logging
from dataclasses import asdict

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.config import Settings, get_settings
from app.core.errors import ServiceUnavailable, Unauthorized
from app.db.session import get_db
from app.services.ai.client import LLMClient, get_llm_client
from app.services.push import PushSender, get_push_sender
from app.services.reminders import run_tick

router = APIRouter(prefix="/internal", tags=["internal"])
logger = logging.getLogger(__name__)


def get_optional_push_sender(settings: Settings = Depends(get_settings)) -> PushSender | None:
    """Like get_push_sender, but an unconfigured push service means "no pushes", not 503."""
    try:
        return get_push_sender(settings)
    except ServiceUnavailable:
        return None


def get_optional_llm(
    request: Request, settings: Settings = Depends(get_settings)
) -> LLMClient | None:
    try:
        return get_llm_client(request, settings)
    except ServiceUnavailable:
        return None


@router.api_route("/tick", methods=["GET", "POST"], include_in_schema=False)
def tick(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_settings),
    sender: PushSender | None = Depends(get_optional_push_sender),
    llm: LLMClient | None = Depends(get_optional_llm),
) -> dict:
    if not settings.cron_secret:
        raise ServiceUnavailable(code="cron_not_configured", message="Cron is not configured")
    expected = f"Bearer {settings.cron_secret}"
    if authorization is None or not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise Unauthorized(code="unauthorized", message="Invalid cron credentials")
    report = run_tick(db, clock, settings, sender, llm)
    db.commit()
    logger.info(
        "tick: reminders=%d summary=%s review=%s", report.reminders, report.summary, report.review
    )
    return asdict(report)
