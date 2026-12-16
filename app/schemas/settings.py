from datetime import time
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

THEME_KEYS = {
    "shinobi-ember",
    "midnight-focus",
    "sunrise",
    "zen-garden",
    "sakura-night",
    "stardust",
    "custom",
}

HexColor = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]


class CustomTheme(BaseModel):
    bg: HexColor
    card: HexColor
    text: HexColor
    muted: HexColor
    accent: HexColor
    accent_ink: HexColor
    done: HexColor
    warm: HexColor
    font: str = Field(min_length=1, max_length=40)
    radius: int = Field(ge=0, le=28)


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    display_name: str
    timezone: str
    week_start: int
    theme: str
    custom_theme: CustomTheme | None
    daily_summary_time: time | None
    reminders_enabled: bool


class SettingsPatch(BaseModel):
    display_name: str | None = Field(default=None, max_length=40)
    timezone: str | None = None
    week_start: int | None = Field(default=None, ge=0, le=6)
    theme: str | None = None
    custom_theme: CustomTheme | None = None
    daily_summary_time: time | None = None
    reminders_enabled: bool | None = None

    @field_validator("timezone")
    @classmethod
    def _valid_timezone(cls, v: str | None) -> str | None:
        if v is None:
            return v
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
            raise ValueError("unknown timezone") from exc
        return v

    @field_validator("theme")
    @classmethod
    def _valid_theme(cls, v: str | None) -> str | None:
        if v is not None and v not in THEME_KEYS:
            raise ValueError("unknown theme")
        return v
