import uuid
from datetime import date

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock, local_today
from app.core.errors import AppError, BadRequest
from app.db.session import get_db
from app.deps import require_device
from app.models import Entry, Routine
from app.models.enums import RoutineStatus, RoutineType
from app.schemas.entry import EntryUpdate, EntryWriteOut
from app.services import entries as svc
from app.services.app_settings import get_app_settings
from app.services.badges import award_badges_for_entry, badge_outs
from app.services.routines import get_routine_or_404
from app.services.rules import entry_view, is_completed, is_late, rule_from_model
from app.services.streaks import current_streak

router = APIRouter(prefix="/entries", tags=["entries"], dependencies=[Depends(require_device)])


def _write_out(db: Session, routine: Routine, entry: Entry, today: date) -> EntryWriteOut:
    settings_row = get_app_settings(db)
    rule = rule_from_model(routine)
    history = svc.load_entries(db, [routine.id], routine.start_date, today)[routine.id]
    view = entry_view(entry)
    new_badges = award_badges_for_entry(db, routine, entry.date, settings_row.week_start, today)
    return EntryWriteOut(
        entry=svc.entry_out(routine.id, entry.date, entry),
        completed=is_completed(rule, view),
        late=is_late(rule, view),
        streak=current_streak(rule, history, today, settings_row.week_start),
        new_badges=badge_outs(db, new_badges),
    )


@router.put("/{routine_id}/{day}", response_model=EntryWriteOut)
def put_entry(
    routine_id: uuid.UUID,
    day: date,
    body: EntryUpdate,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> EntryWriteOut:
    routine = get_routine_or_404(db, routine_id)
    today = local_today(clock, get_app_settings(db).timezone)
    svc.require_writable(routine, day, today)
    entry = svc.get_or_create_entry(db, routine.id, day)
    svc.apply_update(entry, routine, body)
    db.flush()
    out = _write_out(db, routine, entry, today)
    db.commit()
    return out


@router.delete("/{routine_id}/{day}", status_code=204)
def delete_entry(routine_id: uuid.UUID, day: date, db: Session = Depends(get_db)) -> Response:
    routine = get_routine_or_404(db, routine_id)
    if routine.status == RoutineStatus.archived:
        raise AppError(409, "routine_archived", "This routine is archived. Unarchive it first.")
    entry = svc.get_entry(db, routine.id, day)
    if entry is not None:
        db.delete(entry)
        db.flush()
    db.commit()
    return Response(status_code=204)


def _timer_routine(db: Session, routine_id: uuid.UUID, day: date, today: date) -> Routine:
    routine = get_routine_or_404(db, routine_id)
    svc.require_writable(routine, day, today)
    if routine.type != RoutineType.duration:
        raise AppError(
            422, "field_not_allowed", "Timers only work on duration routines.", ["timer"]
        )
    return routine


@router.post("/{routine_id}/{day}/timer/start", response_model=EntryWriteOut)
def start_timer(
    routine_id: uuid.UUID,
    day: date,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> EntryWriteOut:
    today = local_today(clock, get_app_settings(db).timezone)
    routine = _timer_routine(db, routine_id, day, today)
    if day != today:
        raise BadRequest(code="invalid_date", message="The timer only runs for today.")
    entry = svc.get_or_create_entry(db, routine.id, day)
    svc.start_timer(entry, clock.now())
    db.flush()
    out = _write_out(db, routine, entry, today)
    db.commit()
    return out


@router.post("/{routine_id}/{day}/timer/stop", response_model=EntryWriteOut)
def stop_timer(
    routine_id: uuid.UUID,
    day: date,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> EntryWriteOut:
    today = local_today(clock, get_app_settings(db).timezone)
    routine = _timer_routine(db, routine_id, day, today)
    entry = svc.get_entry(db, routine.id, day)
    svc.stop_timer(entry, clock.now())
    assert entry is not None
    db.flush()
    out = _write_out(db, routine, entry, today)
    db.commit()
    return out
