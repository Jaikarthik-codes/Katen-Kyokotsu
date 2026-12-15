"""Pure XP and level calculations (spec section 7). No database access."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LevelProgress:
    level: int
    xp_into_level: int
    xp_for_next: int  # XP span of the current level (needed to reach the next one)


def xp_for(completions: int, on_time: int, perfect_days: int) -> int:
    return 10 * completions + 5 * on_time + 20 * perfect_days


def _level_start(n: int) -> int:
    return 50 * n * (n - 1)


def level_progress(xp: int) -> LevelProgress:
    xp = max(xp, 0)
    level = 1
    while _level_start(level + 1) <= xp:
        level += 1
    start = _level_start(level)
    return LevelProgress(
        level=level,
        xp_into_level=xp - start,
        xp_for_next=_level_start(level + 1) - start,
    )
