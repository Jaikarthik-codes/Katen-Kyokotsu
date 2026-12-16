from app.services.badges import STREAK_THRESHOLDS


def test_streak_thresholds():
    assert STREAK_THRESHOLDS == (3, 7, 14, 30, 60, 100, 365)
