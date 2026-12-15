from datetime import date as Date
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.schemas.gamification import BadgeOut


def _half_hours(v: float | None) -> float | None:
    if v is not None and (v * 2) != int(v * 2):
        raise ValueError("sleep_hours must be a multiple of 0.5")
    return v


class JournalIn(BaseModel):
    mood: Annotated[int, Field(ge=1, le=5)] | None = None
    energy: Annotated[int, Field(ge=1, le=5)] | None = None
    sleep_hours: Annotated[float, Field(ge=0, le=24), AfterValidator(_half_hours)] | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None


class JournalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: Date
    mood: int | None
    energy: int | None
    sleep_hours: float | None
    note: str | None


class JournalWriteOut(JournalOut):
    new_badges: list[BadgeOut]
