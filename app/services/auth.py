import hmac
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.config import Settings
from app.core.errors import Conflict, Forbidden, RateLimited, Unauthorized
from app.core.security import (
    LOCKOUT_MINUTES,
    MAX_FAILED_UNLOCKS,
    SESSION_DAYS,
    hash_pin,
    hash_token,
    new_device_token,
    verify_pin,
)
from app.models import AppSettings, Category, DeviceSession
from app.services.app_settings import get_app_settings

DEFAULT_CATEGORIES = (
    ("Health", "#22C55E", "heart"),
    ("Mind", "#A78BFA", "brain"),
    ("Study", "#38BDF8", "book"),
    ("Work", "#F59E0B", "briefcase"),
)
LAST_SEEN_INTERVAL = timedelta(minutes=10)


def _create_device(db: Session, clock: Clock, user_agent: str) -> str:
    token = new_device_token()
    now = clock.now()
    db.add(
        DeviceSession(
            token_hash=hash_token(token),
            label=(user_agent or "")[:255],
            last_seen_at=now,
            expires_at=now + timedelta(days=SESSION_DAYS),
        )
    )
    db.flush()
    return token


def setup_pin(
    db: Session, settings: Settings, clock: Clock, setup_token: str, pin: str, user_agent: str
) -> str:
    expected = settings.setup_token
    if not expected or not hmac.compare_digest(setup_token.encode(), expected.encode()):
        raise Forbidden("setup_not_allowed", "Setup is not allowed with that token.")
    row = get_app_settings(db, lock=True)
    if row.pin_hash is not None:
        raise Conflict("already_set", "A PIN is already set.")
    row.pin_hash = hash_pin(pin)
    row.failed_unlocks = 0
    row.locked_until = None
    if not db.scalars(select(Category.id).limit(1)).first():
        for position, (name, color, icon) in enumerate(DEFAULT_CATEGORIES):
            db.add(Category(name=name, color=color, icon=icon, position=position))
    db.flush()
    return _create_device(db, clock, user_agent)


def _check_pin(db: Session, clock: Clock, pin: str) -> AppSettings:
    """Verify a PIN under the lockout rules. Raises AppError; the caller must commit
    the failure counter (the router does so before re-raising)."""
    row = get_app_settings(db, lock=True)
    if row.pin_hash is None:
        raise Conflict("pin_not_set", "No PIN has been set up yet.")
    now = clock.now()
    if row.locked_until is not None:
        if row.locked_until > now:
            remaining = int((row.locked_until - now).total_seconds()) + 1
            raise RateLimited(
                "too_many_attempts",
                "Too many wrong PINs. Try again later.",
                {"retry_after_seconds": remaining},
            )
        row.locked_until = None
        row.failed_unlocks = 0
    if verify_pin(pin, row.pin_hash):
        row.failed_unlocks = 0
        row.locked_until = None
        db.flush()
        return row
    row.failed_unlocks += 1
    if row.failed_unlocks >= MAX_FAILED_UNLOCKS:
        row.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
    db.flush()
    raise Unauthorized(
        "wrong_pin",
        "Wrong PIN.",
        {"attempts_left": max(0, MAX_FAILED_UNLOCKS - row.failed_unlocks)},
    )


def unlock(db: Session, clock: Clock, pin: str, user_agent: str) -> str:
    _check_pin(db, clock, pin)
    return _create_device(db, clock, user_agent)


def lock(db: Session, token: str) -> None:
    device = db.scalars(
        select(DeviceSession).where(DeviceSession.token_hash == hash_token(token))
    ).one_or_none()
    if device is not None and device.revoked_at is None:
        device.revoked_at = func.now()
        db.flush()


def revoke_all(db: Session, clock: Clock) -> int:
    now = clock.now()
    devices = db.scalars(select(DeviceSession).where(DeviceSession.revoked_at.is_(None))).all()
    for d in devices:
        d.revoked_at = now
    db.flush()
    return len(devices)


def change_pin(db: Session, clock: Clock, current_pin: str, new_pin: str) -> None:
    row = _check_pin(db, clock, current_pin)
    row.pin_hash = hash_pin(new_pin)
    db.flush()


def find_device(db: Session, clock: Clock, token: str | None) -> DeviceSession | None:
    if not token:
        return None
    now = clock.now()
    device = db.scalars(
        select(DeviceSession).where(DeviceSession.token_hash == hash_token(token))
    ).one_or_none()
    if device is None or device.revoked_at is not None or device.expires_at <= now:
        return None
    if now - device.last_seen_at >= LAST_SEEN_INTERVAL:
        device.last_seen_at = now  # left pending; the caller decides whether to commit
    return device
