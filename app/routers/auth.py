from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import COOKIE_NAME, SESSION_DAYS
from app.db.session import get_db
from app.deps import require_device
from app.models import DeviceSession
from app.schemas.auth import AuthStatus, ChangePinIn, DeviceOut, SetupIn, UnlockIn
from app.services import auth as auth_service
from app.services.app_settings import get_app_settings

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        samesite="lax",
        path="/",
        secure=settings.env == "production",
    )


def _clear_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.env == "production",
    )


@router.get("/status", response_model=AuthStatus)
def status(
    request: Request, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> AuthStatus:
    device = auth_service.find_device(db, clock, request.cookies.get(COOKIE_NAME))
    pin_set = get_app_settings(db).pin_hash is not None
    db.commit()
    return AuthStatus(pin_set=pin_set, unlocked=device is not None)


@router.post("/setup", response_model=AuthStatus)
def setup(
    body: SetupIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_settings),
) -> AuthStatus:
    try:
        token = auth_service.setup_pin(
            db,
            settings,
            clock,
            body.setup_token,
            body.pin,
            request.headers.get("user-agent", ""),
        )
    except AppError:
        db.rollback()
        raise
    db.commit()
    _set_cookie(response, token, settings)
    return AuthStatus(pin_set=True, unlocked=True)


@router.post("/unlock", response_model=AuthStatus)
def unlock(
    body: UnlockIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_settings),
) -> AuthStatus:
    try:
        token = auth_service.unlock(db, clock, body.pin, request.headers.get("user-agent", ""))
    except AppError:
        db.commit()  # persist the failed-attempt counter / lockout before reporting the error
        raise
    db.commit()
    _set_cookie(response, token, settings)
    return AuthStatus(pin_set=True, unlocked=True)


@router.post("/lock", status_code=204, dependencies=[Depends(require_device)])
def lock(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    auth_service.lock(db, request.cookies.get(COOKIE_NAME, ""))
    db.commit()
    response = Response(status_code=204)
    _clear_cookie(response, settings)
    return response


@router.post("/revoke-all", dependencies=[Depends(require_device)])
def revoke_all(
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_settings),
) -> dict[str, int]:
    count = auth_service.revoke_all(db, clock)
    db.commit()
    return {"revoked": count}


@router.put("/pin", status_code=204, dependencies=[Depends(require_device)])
def change_pin(
    body: ChangePinIn, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> Response:
    try:
        auth_service.change_pin(db, clock, body.current_pin, body.new_pin)
    except AppError:
        db.commit()
        raise
    db.commit()
    return Response(status_code=204)


@router.get("/devices", response_model=list[DeviceOut])
def devices(
    device: DeviceSession = Depends(require_device),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> list[DeviceOut]:
    rows = db.scalars(
        select(DeviceSession)
        .where(DeviceSession.revoked_at.is_(None), DeviceSession.expires_at > clock.now())
        .order_by(DeviceSession.created_at)
    ).all()
    return [
        DeviceOut(
            id=d.id,
            label=d.label,
            created_at=d.created_at,
            last_seen_at=d.last_seen_at,
            current=d.id == device.id,
        )
        for d in rows
    ]
