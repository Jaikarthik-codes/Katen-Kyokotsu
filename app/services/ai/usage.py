from datetime import date

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import RateLimited
from app.models import AIUsage


def consume_ai_call(db: Session, local_date: date, cap: int) -> None:
    """Count one AI call for `local_date`; over the daily cap raises 429 ai_daily_limit."""
    db.execute(
        insert(AIUsage)
        .values(local_date=local_date, calls=0)
        .on_conflict_do_nothing(index_elements=["local_date"])
    )
    row = db.scalars(
        select(AIUsage)
        .where(AIUsage.local_date == local_date)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    if row.calls >= cap:
        raise RateLimited(
            code="ai_daily_limit",
            message=f"Daily AI limit of {cap} calls reached. Try again tomorrow.",
        )
    row.calls += 1
    db.flush()


def refund_ai_call(db: Session, local_date: date) -> None:
    """Give back one call counted for `local_date`: for failures the gateway did not bill (R20)."""
    db.execute(
        update(AIUsage)
        .where(AIUsage.local_date == local_date, AIUsage.calls > 0)
        .values(calls=AIUsage.calls - 1)
    )
