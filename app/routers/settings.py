from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_device
from app.schemas.settings import SettingsOut, SettingsPatch
from app.services.app_settings import get_app_settings

router = APIRouter(prefix="/settings", tags=["settings"], dependencies=[Depends(require_device)])


@router.get("", response_model=SettingsOut)
def read_settings(db: Session = Depends(get_db)) -> SettingsOut:
    row = get_app_settings(db)
    db.commit()
    return SettingsOut.model_validate(row)


@router.patch("", response_model=SettingsOut)
def patch_settings(body: SettingsPatch, db: Session = Depends(get_db)) -> SettingsOut:
    row = get_app_settings(db, lock=True)
    for field in body.model_fields_set:
        value = getattr(body, field)
        if field == "custom_theme" and value is not None:
            value = value.model_dump()
        # these columns are non-nullable: an explicit null means "leave unchanged"
        if value is None and field in {
            "display_name",
            "timezone",
            "week_start",
            "theme",
            "reminders_enabled",
        }:
            continue
        setattr(row, field, value)
    db.flush()
    out = SettingsOut.model_validate(row)
    db.commit()
    return out
