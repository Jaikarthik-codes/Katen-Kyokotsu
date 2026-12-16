from datetime import time

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AppSettings


def get_app_settings(db: Session, *, lock: bool = False) -> AppSettings:
    """Get the singleton settings row (id=1), creating it with defaults if missing.

    With lock=True the row is locked (SELECT ... FOR UPDATE) for the transaction.
    """
    stmt = select(AppSettings).where(AppSettings.id == 1)
    if lock:
        stmt = stmt.with_for_update()
    row = db.scalars(stmt).one_or_none()
    if row is None:
        db.execute(
            insert(AppSettings)
            .values(
                id=1,
                display_name="",
                timezone=get_settings().default_timezone,
                week_start=0,
                theme="shinobi-ember",
                reminders_enabled=True,
                daily_summary_time=time(21, 30),
                failed_unlocks=0,
            )
            .on_conflict_do_nothing(index_elements=["id"])
        )
        db.flush()
        row = db.scalars(stmt.execution_options(populate_existing=True)).one()
    return row
