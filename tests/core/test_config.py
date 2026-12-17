import pytest
from pydantic import ValidationError

from app.core.config import Settings, normalize_db_url


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("postgres://u:p@h:5432/db", "postgresql+psycopg://u:p@h:5432/db"),
        ("postgresql://u:p@h/db?sslmode=require", "postgresql+psycopg://u:p@h/db?sslmode=require"),
        ("postgresql+psycopg://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
    ],
)
def test_normalize_db_url(raw, expected):
    assert normalize_db_url(raw) == expected


@pytest.fixture
def clean_env(monkeypatch):
    for name in ("ENV", "VERCEL_ENV", "DATABASE_URL", "DATABASE_URL_UNPOOLED"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.mark.parametrize("vercel_env", ["production", "preview"])
def test_vercel_deploys_default_to_production(clean_env, vercel_env):
    clean_env.setenv("VERCEL_ENV", vercel_env)
    clean_env.setenv("DATABASE_URL", "postgres://u:p@h/db")
    assert Settings(_env_file=None).env == "production"


def test_vercel_development_does_not_force_production(clean_env):
    clean_env.setenv("VERCEL_ENV", "development")
    assert Settings(_env_file=None).env == "development"


def test_explicit_env_wins_over_vercel_env(clean_env):
    clean_env.setenv("VERCEL_ENV", "production")
    clean_env.setenv("ENV", "development")
    assert Settings(_env_file=None).env == "development"


def test_production_requires_database_url(clean_env):
    clean_env.setenv("ENV", "production")
    with pytest.raises(ValidationError, match="DATABASE_URL must be set in production"):
        Settings(_env_file=None)


def test_vercel_production_without_database_url_fails_closed(clean_env):
    clean_env.setenv("VERCEL_ENV", "production")
    with pytest.raises(ValidationError, match="DATABASE_URL must be set in production"):
        Settings(_env_file=None)


def test_production_with_database_url_is_ok(clean_env):
    clean_env.setenv("ENV", "production")
    clean_env.setenv("DATABASE_URL", "postgres://u:p@h/db")
    assert Settings(_env_file=None).database_url == "postgres://u:p@h/db"


def test_development_keeps_localhost_default(clean_env):
    assert "localhost" in Settings(_env_file=None).database_url


def test_migration_url_prefers_unpooled(clean_env):
    s = Settings(
        _env_file=None,
        database_url="postgres://u:p@pooled/db",
        database_url_unpooled="postgres://u:p@direct/db",
    )
    assert s.migration_database_url == "postgresql+psycopg://u:p@direct/db"


def test_migration_url_falls_back_to_database_url(clean_env):
    s = Settings(_env_file=None, database_url="postgres://u:p@pooled/db")
    assert s.migration_database_url == "postgresql+psycopg://u:p@pooled/db"


def test_developer_dotenv_secrets_do_not_reach_tests(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(
        "AI_GATEWAY_API_KEY=real-ai-key\nVAPID_PRIVATE_KEY=real-vapid\nVAPID_PUBLIC_KEY=pub\n"
    )
    monkeypatch.chdir(tmp_path)
    s = Settings()
    assert s.ai_gateway_api_key == ""
    assert s.vapid_private_key == "" and s.vapid_public_key == ""
