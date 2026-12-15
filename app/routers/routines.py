import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock, local_today
from app.core.errors import Conflict
from app.db.session import get_db
from app.deps import require_device
from app.models import Routine
from app.schemas.routine import (
    OrderIn,
    RoutineIn,
    RoutineOut,
    RoutinePatch,
    validate_routine_fields,
)
from app.services import routines as svc
from app.services.app_settings import get_app_settings

router = APIRouter(prefix="/routines", tags=["routines"], dependencies=[Depends(require_device)])


def _today(db: Session, clock: Clock) -> date:
    return local_today(clock, get_app_settings(db).timezone)


@router.get("", response_model=list[RoutineOut])
def list_routines(
    status: Literal["active", "paused", "archived", "all"] | None = None,
    db: Session = Depends(get_db),
) -> list[Routine]:
    stmt = select(Routine)
    if status is None:
        stmt = stmt.where(Routine.status.in_(svc.OPEN_STATUSES))
    elif status != "all":
        stmt = stmt.where(Routine.status == status)
    return list(db.scalars(stmt.order_by(Routine.position, Routine.created_at)))


@router.post("", response_model=RoutineOut, status_code=201)
def create_routine(
    body: RoutineIn, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> Routine:
    values = body.model_dump()
    validate_routine_fields(values)
    svc.check_category(db, body.category_id)
    if values["start_date"] is None:
        values["start_date"] = _today(db, clock)
    routine = Routine(**values, position=svc.next_position(db))
    db.add(routine)
    db.flush()
    db.commit()
    return routine


@router.put("/order", status_code=204)
def order_routines(body: OrderIn, db: Session = Depends(get_db)) -> Response:
    svc.reorder(db, body.ids)
    db.commit()
    return Response(status_code=204)


@router.get("/{routine_id}", response_model=RoutineOut)
def get_routine(routine_id: uuid.UUID, db: Session = Depends(get_db)) -> Routine:
    return svc.get_routine_or_404(db, routine_id)


@router.patch("/{routine_id}", response_model=RoutineOut)
def patch_routine(
    routine_id: uuid.UUID, body: RoutinePatch, db: Session = Depends(get_db)
) -> Routine:
    routine = svc.get_routine_or_404(db, routine_id)
    changes = body.model_dump(exclude_unset=True)
    for required in ("name", "type", "time_of_day", "schedule_type", "icon", "start_date"):
        if required in changes and changes[required] is None:
            changes.pop(required)  # non-nullable fields: null means "unchanged"
    if "type" in changes and changes["type"] != routine.type and svc.has_entries(db, routine):
        raise Conflict(
            code="type_locked",
            message="This routine already has entries, so its type can't be changed.",
        )
    merged = {**svc.routine_values(routine), **changes}
    validate_routine_fields(merged)
    if "category_id" in changes:
        svc.check_category(db, changes["category_id"])
    for field, value in changes.items():
        setattr(routine, field, value)
    db.flush()
    db.refresh(routine)
    db.commit()
    return routine


@router.delete("/{routine_id}", status_code=204)
def delete_routine(routine_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    routine = svc.get_routine_or_404(db, routine_id)
    if svc.has_entries(db, routine):
        raise Conflict(
            code="has_entries",
            message="This routine has entries. Archive it instead of deleting.",
        )
    db.delete(routine)
    db.flush()
    db.commit()
    return Response(status_code=204)


@router.post("/{routine_id}/pause", response_model=RoutineOut)
def pause(
    routine_id: uuid.UUID, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> Routine:
    routine = svc.get_routine_or_404(db, routine_id)
    svc.pause_routine(routine, _today(db, clock))
    db.flush()
    db.commit()
    return routine


@router.post("/{routine_id}/resume", response_model=RoutineOut)
def resume(
    routine_id: uuid.UUID, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> Routine:
    routine = svc.get_routine_or_404(db, routine_id)
    svc.resume_routine(db, routine, _today(db, clock))
    db.commit()
    return routine


@router.post("/{routine_id}/archive", response_model=RoutineOut)
def archive(
    routine_id: uuid.UUID, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> Routine:
    routine = svc.get_routine_or_404(db, routine_id)
    svc.archive_routine(routine, _today(db, clock))
    db.flush()
    db.commit()
    return routine


@router.post("/{routine_id}/unarchive", response_model=RoutineOut)
def unarchive(
    routine_id: uuid.UUID, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> Routine:
    routine = svc.get_routine_or_404(db, routine_id)
    svc.unarchive_routine(db, routine, _today(db, clock))
    db.flush()
    db.commit()
    return routine
