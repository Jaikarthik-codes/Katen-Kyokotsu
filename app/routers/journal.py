from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock, local_today
from app.core.errors import BadRequest, NotFound
from app.db.session import get_db
from app.deps import require_device
from app.models.journal import JournalEntry
from app.schemas.journal import JournalIn, JournalOut, JournalWriteOut
from app.services.app_settings import get_app_settings
from app.services.badges import award_badges_for_journal, badge_outs

router = APIRouter(prefix="/journal", tags=["journal"], dependencies=[Depends(require_device)])

MAX_RANGE_DAYS = 366


def _journal_out(row: JournalEntry) -> JournalOut:
    return JournalOut(
        date=row.date,
        mood=row.mood,
        energy=row.energy,
        sleep_hours=None if row.sleep_hours is None else float(row.sleep_hours),
        note=row.note,
    )


@router.get("", response_model=list[JournalOut])
def list_journal(
    from_: Annotated[date, Query(alias="from")],
    to: date,
    db: Session = Depends(get_db),
) -> list[JournalOut]:
    if from_ > to:
        raise BadRequest(code="invalid_range", message="'from' must be on or before 'to'.")
    if (to - from_).days + 1 > MAX_RANGE_DAYS:
        raise BadRequest(
            code="range_too_large", message=f"The range can be at most {MAX_RANGE_DAYS} days."
        )
    rows = db.scalars(
        select(JournalEntry)
        .where(JournalEntry.date >= from_, JournalEntry.date <= to)
        .order_by(JournalEntry.date)
    ).all()
    return [_journal_out(r) for r in rows]


@router.get("/{day}", response_model=JournalOut)
def get_journal(day: date, db: Session = Depends(get_db)) -> JournalOut:
    row = db.scalar(select(JournalEntry).where(JournalEntry.date == day))
    if row is None:
        raise NotFound(code="journal_not_found", message="No journal entry for that date.")
    return _journal_out(row)


@router.put("/{day}", response_model=JournalWriteOut)
def put_journal(
    day: date,
    body: JournalIn,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> JournalWriteOut:
    today = local_today(clock, get_app_settings(db).timezone)
    if day > today:
        raise BadRequest(
            code="invalid_date", message="Cannot write a journal entry for the future."
        )
    row = db.scalar(select(JournalEntry).where(JournalEntry.date == day))
    if row is None:
        row = JournalEntry(date=day)
        db.add(row)
    row.mood = body.mood
    row.energy = body.energy
    row.sleep_hours = None if body.sleep_hours is None else Decimal(str(body.sleep_hours))
    row.note = body.note
    db.flush()
    new_badges = award_badges_for_journal(db, day)
    out = JournalWriteOut(**_journal_out(row).model_dump(), new_badges=badge_outs(db, new_badges))
    db.commit()
    return out
