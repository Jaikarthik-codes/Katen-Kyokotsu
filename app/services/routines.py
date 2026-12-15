import uuid
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, Conflict, NotFound
from app.models import Category, Entry, Routine
from app.models.enums import RoutineStatus, SkipReason
from app.services.rules import is_scheduled, rule_from_model

OPEN_STATUSES = (RoutineStatus.active, RoutineStatus.paused)
ROUTINE_FIELDS = (
    "name",
    "description",
    "type",
    "target_count",
    "unit",
    "target_minutes",
    "target_time",
    "time_of_day",
    "schedule_type",
    "weekdays",
    "times_per_week",
    "category_id",
    "icon",
    "reminder_time",
    "start_date",
)


def get_routine_or_404(db: Session, routine_id: uuid.UUID) -> Routine:
    routine = db.get(Routine, routine_id)
    if routine is None:
        raise NotFound(code="not_found", message="Routine not found.")
    return routine


def check_category(db: Session, category_id: uuid.UUID | None) -> None:
    if category_id is not None and db.get(Category, category_id) is None:
        raise NotFound(code="not_found", message="Category not found.")


def routine_values(routine: Routine) -> dict[str, Any]:
    return {f: getattr(routine, f) for f in ROUTINE_FIELDS}


def has_entries(db: Session, routine: Routine) -> bool:
    return (
        db.scalars(select(Entry.id).where(Entry.routine_id == routine.id).limit(1)).first()
        is not None
    )


def next_position(db: Session) -> int:
    max_pos = db.scalar(select(func.max(Routine.position)))
    return 0 if max_pos is None else max_pos + 1


def pause_routine(routine: Routine, today: date) -> None:
    if routine.status != RoutineStatus.active:
        raise Conflict(code="invalid_status", message="Only active routines can be paused.")
    routine.status = RoutineStatus.paused
    routine.paused_at = today


def _backfill_paused(db: Session, routine: Routine, today: date) -> int:
    """Add skipped(paused) entries for scheduled days from paused_at to yesterday that
    have no entry, then clear paused_at. Returns the count added."""
    count = 0
    if routine.paused_at is not None and routine.paused_at < today:
        existing = set(
            db.scalars(
                select(Entry.date).where(
                    Entry.routine_id == routine.id,
                    Entry.date >= routine.paused_at,
                    Entry.date < today,
                )
            )
        )
        rule = rule_from_model(routine)
        day = routine.paused_at
        while day < today:
            if day not in existing and is_scheduled(rule, day):
                db.add(
                    Entry(
                        routine_id=routine.id,
                        date=day,
                        skipped=True,
                        skip_reason=SkipReason.paused,
                    )
                )
                count += 1
            day += timedelta(days=1)
    routine.paused_at = None
    db.flush()
    return count


def resume_routine(db: Session, routine: Routine, today: date) -> int:
    """Resume a paused routine, back-filling skipped(paused) entries for scheduled
    days from paused_at to yesterday that have no entry. Returns the count added."""
    if routine.status != RoutineStatus.paused:
        raise Conflict(code="invalid_status", message="Only paused routines can be resumed.")
    count = _backfill_paused(db, routine, today)
    routine.status = RoutineStatus.active
    return count


def archive_routine(routine: Routine, today: date) -> None:
    """An archived stretch counts like a pause: keep an existing paused_at, else start now."""
    if routine.status == RoutineStatus.archived:
        raise Conflict(code="invalid_status", message="Routine is already archived.")
    if routine.paused_at is None:
        routine.paused_at = today
    routine.status = RoutineStatus.archived


def unarchive_routine(db: Session, routine: Routine, today: date) -> int:
    if routine.status != RoutineStatus.archived:
        raise Conflict(code="invalid_status", message="Only archived routines can be unarchived.")
    count = _backfill_paused(db, routine, today)
    routine.status = RoutineStatus.active
    return count


def reorder(db: Session, ids: list[uuid.UUID]) -> None:
    current = list(db.scalars(select(Routine).where(Routine.status.in_(OPEN_STATUSES))))
    if len(set(ids)) != len(ids) or set(ids) != {r.id for r in current}:
        raise BadRequest(
            code="order_mismatch",
            message="ids must list every active and paused routine exactly once.",
        )
    by_id = {r.id: r for r in current}
    for position, routine_id in enumerate(ids):
        by_id[routine_id].position = position
    db.flush()
