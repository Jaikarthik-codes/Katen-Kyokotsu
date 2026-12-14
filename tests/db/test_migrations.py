from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

import app.models  # noqa: F401
from app.db.base import Base


def test_upgrade_head_creates_all_tables(db):
    names = set(inspect(db.get_bind()).get_table_names())
    assert {
        "app_settings",
        "device_sessions",
        "categories",
        "routines",
        "entries",
        "journal_entries",
        "push_subscriptions",
        "notification_log",
        "ai_reviews",
        "ai_usage",
        "badges",
    } <= names


def test_models_match_migrations(db):
    ctx = MigrationContext.configure(db.connection())
    assert compare_metadata(ctx, Base.metadata) == []
