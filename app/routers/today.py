from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock, local_today
from app.core.errors import BadRequest
from app.db.session import get_db
from app.deps import require_device
from app.schemas.today import TodayOut
from app.services.app_settings import get_app_settings
from app.services.today import build_today

router = APIRouter(prefix="/today", tags=["today"], dependencies=[Depends(require_device)])


@router.get("", response_model=TodayOut)
def get_today(
    date: date | None = None, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> TodayOut:
    settings_row = get_app_settings(db)
    today = local_today(clock, settings_row.timezone)
    day = date or today
    if day > today:
        raise BadRequest(code="invalid_date", message="You can't view a future date.")
    return build_today(db, day, settings_row.week_start)
