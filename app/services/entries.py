import uuid
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, BadRequest, Conflict
from app.models import Entry, Routine
from app.models.enums import RoutineStatus, RoutineType, SkipReason
from app.schemas.entry import EntryOut, EntryUpdate
from app.services.rules import EntryView, entry_view

MIN_TIMER_SECONDS = 30


def load_entries(
    db: Session, routine_ids: list[uuid.UUID], start: date, end: date
) -> dict[uuid.UUID, dict[date, EntryView]]:
    """Entries per routine within [start, end], keyed by date. Every id gets a key."""
    result: dict[uuid.UUID, dict[date, EntryView]] = {rid: {} for rid in routine_ids}
    if not routine_ids:
        return result
    rows = db.scalars(
        select(Entry).where(
            Entry.routine_id.in_(routine_ids), Entry.date >= start, Entry.date <= end
        )
    )
    for e in rows:
        result[e.routine_id][e.date] = entry_view(e)
    return result


def entry_out(routine_id: uuid.UUID, d: date, e: Entry | None) -> EntryOut:
    return EntryOut(
        routine_id=routine_id,
        date=d,
        done=bool(e and e.done),
        value=(e.value or 0) if e else 0,
        logged_time=e.logged_time if e else None,
        skipped=bool(e and e.skipped),
        skip_reason=e.skip_reason if e else None,
        note=e.note if e else None,
        timer_started_at=e.timer_started_at if e else None,
    )


def get_entry(db: Session, routine_id: uuid.UUID, d: date) -> Entry | None:
    return db.scalars(select(Entry).where(Entry.routine_id == routine_id, Entry.date == d)).first()


def get_or_create_entry(db: Session, routine_id: uuid.UUID, d: date) -> Entry:
    entry = get_entry(db, routine_id, d)
    if entry is None:
        entry = Entry(routine_id=routine_id, date=d, done=False, skipped=False)
        db.add(entry)
    return entry


def require_writable(routine: Routine, d: date, today: date) -> None:
    if routine.status == RoutineStatus.archived:
        raise Conflict(
            code="routine_archived", message="This routine is archived. Unarchive it first."
        )
    if d > today:
        raise BadRequest(code="invalid_date", message="You can't log an entry for a future date.")
    if d < routine.start_date:
        raise BadRequest(
            code="invalid_date", message="That date is before the routine's start date."
        )


def _not_allowed(field: str, routine: Routine) -> AppError:
    return AppError(
        422,
        "field_not_allowed",
        f"{field} can't be set on a {routine.type.value} routine.",
        [field],
    )


_TYPE_FIELD = {
    RoutineType.check: "done",
    RoutineType.count: "value",
    RoutineType.duration: "value",
    RoutineType.time: "logged_time",
}


def apply_update(entry: Entry, routine: Routine, body: EntryUpdate) -> None:
    changes = body.model_dump(exclude_unset=True)
    own = _TYPE_FIELD[routine.type]
    for field in ("done", "value", "logged_time"):
        if field in changes and field != own:
            raise _not_allowed(field, routine)
    if changes.get("skipped") is None:
        changes.pop("skipped", None)
    for field in ("done", "value"):
        if field in changes and changes[field] is None:
            changes.pop(field)
    skipping = changes.get("skipped") is True
    if "skip_reason" in changes and not (skipping or (entry.skipped and "skipped" not in changes)):
        raise AppError(
            422,
            "field_not_allowed",
            "skip_reason can only be set on a skipped entry.",
            ["skip_reason"],
        )

    if skipping:
        entry.skipped = True
        entry.skip_reason = changes.get("skip_reason") or SkipReason.other
        entry.done = False
        entry.value = None
        entry.logged_time = None
        entry.timer_started_at = None
    else:
        progress = any(changes.get(f) is not None for f in ("done", "value", "logged_time"))
        if changes.get("skipped") is False or progress:
            entry.skipped = False
            entry.skip_reason = None
        if "skip_reason" in changes and entry.skipped:
            entry.skip_reason = changes["skip_reason"] or SkipReason.other
        for field in ("done", "value", "logged_time"):
            if field in changes:
                setattr(entry, field, changes[field])
    if "note" in changes:
        entry.note = changes["note"]


def start_timer(entry: Entry, now: datetime) -> None:
    if entry.timer_started_at is not None:
        raise Conflict(code="timer_running", message="The timer is already running.")
    entry.skipped = False
    entry.skip_reason = None
    entry.timer_started_at = now


def stop_timer(entry: Entry | None, now: datetime) -> None:
    if entry is None or entry.timer_started_at is None:
        raise Conflict(code="timer_not_running", message="The timer isn't running.")
    elapsed = (now - entry.timer_started_at).total_seconds()
    added = max(1, round(elapsed / 60)) if elapsed >= MIN_TIMER_SECONDS else 0
    entry.value = (entry.value or 0) + added
    entry.timer_started_at = None
