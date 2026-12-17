from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings

router = APIRouter()


@router.get("/health")
def health(_settings: Settings = Depends(get_settings)) -> dict[str, str]:
    # Resolving the settings makes a misconfigured deploy (R22) answer 500, not "ok".
    return {"status": "ok"}
