from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.config import Settings, get_settings
from app.core.errors import Unauthorized
from app.core.security import COOKIE_NAME
from app.db.session import get_db
from app.models import DeviceSession
from app.services import auth as auth_service


def require_device(
    request: Request, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> DeviceSession:
    device = auth_service.find_device(db, clock, request.cookies.get(COOKIE_NAME))
    if device is None:
        raise Unauthorized("locked", "Device is locked. Enter your PIN.")
    if db.dirty:  # throttled last_seen_at; skip the commit (and reconnect) otherwise
        db.commit()
    return device


def docs_guard(
    request: Request,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_settings),
) -> None:
    if settings.env == "production":
        require_device(request, db, clock)
