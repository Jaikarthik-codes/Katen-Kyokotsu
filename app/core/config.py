from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_db_url(url: str) -> str:
    """Force the psycopg 3 driver regardless of how the provider spells the URL."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    env: Literal["development", "test", "production"] = "development"
    vercel_env: str = ""
    database_url: str = "postgresql+psycopg://routine:routine@localhost:5432/routine_dev"
    database_url_unpooled: str = ""
    setup_token: str = ""
    cron_secret: str = ""
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = ""
    ai_model: str = "anthropic/claude-sonnet-5.5"
    ai_gateway_base_url: str = "https://ai-gateway.vercel.sh"
    ai_gateway_api_key: str = ""
    ai_daily_cap: int = 30
    default_timezone: str = "Asia/Kolkata"

    @model_validator(mode="before")
    @classmethod
    def _production_on_vercel(cls, data: dict) -> dict:
        # Fail closed: a forgotten ENV on a Vercel production/preview deploy must not
        # silently run in development mode. An explicit ENV still wins.
        if "env" not in data and data.get("vercel_env") in ("production", "preview"):
            data = {**data, "env": "production"}
        return data

    @model_validator(mode="after")
    def _production_needs_database_url(self) -> "Settings":
        if self.env == "production" and not (
            "database_url" in self.model_fields_set and self.database_url
        ):
            raise ValueError("DATABASE_URL must be set in production")
        return self

    @property
    def migration_database_url(self) -> str:
        """Direct (unpooled) connection for migrations, e.g. Neon without PgBouncer."""
        return normalize_db_url(self.database_url_unpooled or self.database_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
