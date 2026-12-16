from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock, local_today
from app.db.session import get_db
from app.deps import require_device
from app.schemas.gamification import GamificationOut
from app.services.app_settings import get_app_settings
from app.services.badges import build_gamification

router = APIRouter(
    prefix="/gamification", tags=["gamification"], dependencies=[Depends(require_device)]
)


@router.get("", response_model=GamificationOut)
def get_gamification(
    db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> GamificationOut:
    settings_row = get_app_settings(db)
    return build_gamification(
        db, settings_row.week_start, local_today(clock, settings_row.timezone)
    )
