from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AuthStatus(BaseModel):
    pin_set: bool
    unlocked: bool


class SetupIn(BaseModel):
    setup_token: str = Field(max_length=256)
    pin: str = Field(min_length=6, max_length=64)


class UnlockIn(BaseModel):
    pin: str = Field(min_length=1, max_length=64)


class ChangePinIn(BaseModel):
    current_pin: str = Field(min_length=1, max_length=64)
    new_pin: str = Field(min_length=6, max_length=64)


class DeviceOut(BaseModel):
    id: UUID
    label: str
    created_at: datetime
    last_seen_at: datetime
    current: bool
