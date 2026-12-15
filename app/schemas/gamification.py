from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class BadgeOut(BaseModel):
    code: str
    routine_id: UUID | None
    routine_name: str | None
    earned_at: datetime


class GamificationOut(BaseModel):
    xp: int
    level: int
    xp_into_level: int
    xp_for_next_level: int
    completions: int
    badges: list[BadgeOut]
