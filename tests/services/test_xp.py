import pytest

from app.services.xp import level_progress, xp_for


@pytest.mark.parametrize("xp,level", [(0, 1), (99, 1), (100, 2), (299, 2), (300, 3), (600, 4)])
def test_level_progress(xp, level):
    assert level_progress(xp).level == level


def test_level_progress_amounts():
    p = level_progress(150)
    assert (p.level, p.xp_into_level, p.xp_for_next) == (2, 50, 200)


def test_negative_xp_is_level_one():
    assert level_progress(-5).level == 1


def test_xp_for():
    assert xp_for(completions=3, on_time=1, perfect_days=1) == 55
