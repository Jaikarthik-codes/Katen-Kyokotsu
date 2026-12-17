import csv
import io
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.badge import Badge
from app.models.category import Category
from app.models.entry import Entry
from app.models.journal import JournalEntry
from app.models.routine import Routine
from app.schemas.category import CategoryOut
from app.schemas.entry import EntryOut
from app.schemas.journal import JournalOut
from app.schemas.routine import RoutineOut
from app.schemas.settings import SettingsOut
from app.services.app_settings import get_app_settings
from app.services.badges import badge_outs

CSV_HEADER = [
    "date",
    "routine",
    "type",
    "done",
    "value",
    "logged_time",
    "skipped",
    "skip_reason",
    "note",
]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(value: str) -> str:
    """Neutralise spreadsheet formula injection by prefixing a quote."""
    return f"'{value}" if value.startswith(_FORMULA_PREFIXES) else value


def build_export(db: Session, now: datetime) -> dict[str, Any]:
    settings = SettingsOut.model_validate(get_app_settings(db))
    categories = db.scalars(select(Category).order_by(Category.position, Category.name)).all()
    routines = db.scalars(select(Routine).order_by(Routine.position, Routine.name)).unique().all()
    entries = db.scalars(select(Entry).order_by(Entry.date, Entry.routine_id)).all()
    journal = db.scalars(select(JournalEntry).order_by(JournalEntry.date)).all()
    badges = db.scalars(select(Badge).order_by(Badge.earned_at, Badge.code)).all()
    return {
        "exported_at": now,
        "settings": settings,
        "categories": [CategoryOut.model_validate(c) for c in categories],
        "routines": [RoutineOut.model_validate(r) for r in routines],
        "entries": [
            EntryOut(
                routine_id=e.routine_id,
                date=e.date,
                done=e.done,
                value=e.value or 0,
                logged_time=e.logged_time,
                skipped=e.skipped,
                skip_reason=e.skip_reason,
                note=e.note,
                timer_started_at=e.timer_started_at,
            )
            for e in entries
        ],
        "journal": [
            JournalOut(
                date=j.date,
                mood=j.mood,
                energy=j.energy,
                sleep_hours=None if j.sleep_hours is None else float(j.sleep_hours),
                note=j.note,
            )
            for j in journal
        ],
        "badges": badge_outs(db, list(badges)),
    }


def _bool(v: bool) -> str:
    return "true" if v else "false"


def entries_csv(db: Session) -> str:
    rows = db.execute(
        select(Entry, Routine.name, Routine.type)
        .join(Routine, Routine.id == Entry.routine_id)
        .order_by(Entry.date, Routine.name)
    ).all()
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for e, name, rtype in rows:
        writer.writerow(
            [
                e.date.isoformat(),
                csv_safe(name),
                rtype.value,
                _bool(e.done),
                "" if e.value is None else e.value,
                "" if e.logged_time is None else e.logged_time.isoformat(),
                _bool(e.skipped),
                "" if e.skip_reason is None else e.skip_reason.value,
                csv_safe(e.note or ""),
            ]
        )
    return buf.getvalue()
