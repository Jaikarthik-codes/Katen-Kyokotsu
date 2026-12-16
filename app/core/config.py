from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_db_url(url: str) -> str:
    """Force the psycopg 3 driver regardless of how the provider spells the URL."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://routine:routine@localhost:5432/routine_dev"
    setup_token: str = ""
    cron_secret: str = ""
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = ""
    ai_model: str = "anthropic/claude-sonnet-5"
    ai_gateway_base_url: str = "https://ai-gateway.vercel.sh"
    ai_gateway_api_key: str = ""
    ai_daily_cap: int = 30
    default_timezone: str = "Asia/Kolkata"


@lru_cache
def get_settings() -> Settings:
    return Settings()
