from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Badge, RoutineType
from tests.factories import make_entry, make_routine


def test_one_entry_per_routine_per_day(db):
    r = make_routine(db)
    make_entry(db, r, date(2026, 12, 14), done=True)
    with pytest.raises(IntegrityError):
        make_entry(db, r, date(2026, 12, 14), done=False)


def test_count_routine_requires_target(db):
    with pytest.raises(IntegrityError):
        make_routine(db, type=RoutineType.count, target_count=None)


def test_global_badge_cannot_repeat(db):
    db.add(Badge(code="perfect_day", routine_id=None))
    db.flush()
    with pytest.raises(IntegrityError):
        db.add(Badge(code="perfect_day", routine_id=None))
        db.flush()
