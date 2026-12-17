import os
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://routine:routine@localhost:5432/routine_test"
)

os.environ["ENV"] = "test"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["SETUP_TOKEN"] = "test-setup-token"
os.environ["CRON_SECRET"] = "test-cron-secret"
# Environment beats .env in pydantic-settings: blank anything a developer .env could use to
# reach real push / AI services, or that would change the env / database selection.
for _name in (
    "AI_GATEWAY_API_KEY",
    "VERCEL_OIDC_TOKEN",
    "VAPID_PUBLIC_KEY",
    "VAPID_PRIVATE_KEY",
    "VAPID_SUBJECT",
    "VERCEL_ENV",
    "DATABASE_URL_UNPOOLED",
):
    os.environ[_name] = ""

import app.main as app_main  # noqa: E402
from app.core.clock import FixedClock, get_clock  # noqa: E402
from app.core.config import Settings  # noqa: E402

Settings.model_config["env_file"] = None  # tests never read a developer .env
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402


def test_settings(**overrides) -> Settings:
    values = {"env": "test", "cron_secret": "test-cron-secret", "ai_model": "test-model"}
    return Settings(_env_file=None, **{**values, **overrides})


test_settings.__test__ = False  # a helper, not a test, when imported into test modules


@pytest.fixture(scope="session")
def db_engine():
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()


@pytest.fixture
def db(db_engine) -> Iterator[Session]:
    connection = db_engine.connect()
    outer = connection.begin()
    session = Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture
def clock() -> FixedClock:
    # Monday 2026-12-14 10:00 IST
    return FixedClock(datetime(2026, 12, 14, 4, 30, tzinfo=UTC))


@pytest.fixture
def app(db, clock, monkeypatch, tmp_path):
    # A developer's built public/ must not put the SPA catch-all in front of routes tests add.
    monkeypatch.setattr(app_main, "PUBLIC_DIR", tmp_path / "no-public")
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_clock] = lambda: clock
    return app


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def app_overrides(app):
    def _override(dep, value):
        app.dependency_overrides[dep] = lambda: value

    return _override


@pytest.fixture
def unlocked_client(client) -> TestClient:
    r = client.post("/api/auth/setup", json={"setup_token": "test-setup-token", "pin": "246810"})
    assert r.status_code == 200
    return client
