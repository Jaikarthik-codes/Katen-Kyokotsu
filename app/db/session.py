from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.core.config import get_settings, normalize_db_url


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    kwargs: dict = {
        "connect_args": {"prepare_threshold": None},
        "pool_pre_ping": True,
        "hide_parameters": True,  # SQL errors would otherwise log values such as the PIN hash
    }
    if settings.env == "production":
        kwargs["poolclass"] = NullPool
    return create_engine(normalize_db_url(settings.database_url), **kwargs)


def get_db() -> Iterator[Session]:
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session
