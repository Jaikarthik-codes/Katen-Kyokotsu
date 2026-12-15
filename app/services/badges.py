"""Badge awarding and XP totals (spec section 7)."""

import uuid
from collections.abc import Iterable
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Badge, JournalEntry, Routine
from app.models.enums import RoutineStatus, RoutineType
from app.schemas.gamification import BadgeOut, GamificationOut
from app.services.entries import load_entries
from app.services.rules import RoutineRule, is_completed, rule_from_model, week_start_for
from app.services.stats import day_stats
from app.services.streaks import current_streak
from app.services.xp import level_progress, xp_for

STREAK_THRESHOLDS = (3, 7, 14, 30, 60, 100, 365)
JOURNAL_STREAK_DAYS = 7
COMPLETIONS_MILESTONE = 100


def _insert_missing(db: Session, wanted: Iterable[tuple[str, uuid.UUID | None]]) -> list[Badge]:
    """Insert badges that do not exist yet; return only the newly created ones."""
    created: list[Badge] = []
    for code, routine_id in wanted:
        row = db.scalars(
            insert(Badge)
            .values(code=code, routine_id=routine_id)
            .on_conflict_do_nothing(constraint="uq_badges_code_routine")
            .returning(Badge)
        ).one_or_none()
        if row is not None:
            created.append(row)
    db.flush()
    return created


def _rules(db: Session, *, include_archived: bool) -> dict[uuid.UUID, RoutineRule]:
    stmt = select(Routine)
    if not include_archived:
        stmt = stmt.where(Routine.status != RoutineStatus.archived)
    return {r.id: rule_from_model(r) for r in db.scalars(stmt)}


def _completion_counts(
    rules: dict[uuid.UUID, RoutineRule], entries: dict, week_start: int
) -> tuple[int, int]:
    completions = on_time = 0
    for rid, rule in rules.items():
        for entry in entries[rid].values():
            if is_completed(rule, entry):
                completions += 1
                if rule.type == RoutineType.time:
                    on_time += 1
    return completions, on_time


def _load_all(rules: dict[uuid.UUID, RoutineRule], db: Session, end: date, week_start: int) -> dict:
    if not rules:
        return {}
    first = week_start_for(min(r.start_date for r in rules.values()), week_start)
    return load_entries(db, list(rules), first, end)


def _perfect_days(
    rules: dict[uuid.UUID, RoutineRule], entries: dict, start: date, end: date, week_start: int
) -> list[date]:
    stats = day_stats(rules, entries, start, end, week_start)
    return [s.date for s in stats if s.due > 0 and s.completed == s.due]


def award_badges_for_entry(
    db: Session, routine: Routine, d: date, week_start: int, today: date
) -> list[Badge]:
    all_rules = _rules(db, include_archived=True)
    entries = _load_all(all_rules, db, today, week_start)
    rule = all_rules[routine.id]
    if not is_completed(rule, entries[routine.id].get(d)):
        return []

    wanted: list[tuple[str, uuid.UUID | None]] = []
    completions, _ = _completion_counts(all_rules, entries, week_start)
    wanted.append(("first_completion", None))
    if completions >= COMPLETIONS_MILESTONE:
        wanted.append(("completions_100", None))

    live_ids = set(_rules(db, include_archived=False))
    live = {rid: r for rid, r in all_rules.items() if rid in live_ids}
    live_entries = {rid: entries[rid] for rid in live}
    if _perfect_days(live, live_entries, d, d, week_start):
        wanted.append(("perfect_day", None))
    week_first = week_start_for(d, week_start)
    week_last = week_first + timedelta(days=6)
    if week_last <= today:
        stats = day_stats(live, live_entries, week_first, week_last, week_start)
        if all(s.due > 0 and s.completed == s.due for s in stats):
            wanted.append(("perfect_week", None))

    streak = current_streak(rule, entries[routine.id], today, week_start)
    wanted.extend((f"streak_{n}", routine.id) for n in STREAK_THRESHOLDS if streak >= n)
    return _insert_missing(db, wanted)


def award_badges_for_journal(db: Session, d: date) -> list[Badge]:
    first = d - timedelta(days=JOURNAL_STREAK_DAYS - 1)
    count = db.scalar(
        select(func.count()).select_from(JournalEntry).where(JournalEntry.date.between(first, d))
    )
    if count != JOURNAL_STREAK_DAYS:
        return []
    return _insert_missing(db, [("journal_streak_7", None)])


def badge_outs(db: Session, badges: list[Badge]) -> list[BadgeOut]:
    ids = {b.routine_id for b in badges if b.routine_id is not None}
    names = (
        dict(db.execute(select(Routine.id, Routine.name).where(Routine.id.in_(ids))).all())
        if ids
        else {}
    )
    return [
        BadgeOut(
            code=b.code,
            routine_id=b.routine_id,
            routine_name=names.get(b.routine_id),
            earned_at=b.earned_at,
        )
        for b in badges
    ]


def build_gamification(db: Session, week_start: int, today: date) -> GamificationOut:
    all_rules = _rules(db, include_archived=True)
    entries = _load_all(all_rules, db, today, week_start)
    completions, on_time = _completion_counts(all_rules, entries, week_start)
    live = _rules(db, include_archived=False)
    perfect = 0
    if live:
        start = min(r.start_date for r in live.values())
        perfect = len(
            _perfect_days(live, {rid: entries[rid] for rid in live}, start, today, week_start)
        )
    progress = level_progress(xp_for(completions, on_time, perfect))
    badges = db.scalars(select(Badge).order_by(Badge.earned_at, Badge.code)).all()
    return GamificationOut(
        xp=xp_for(completions, on_time, perfect),
        level=progress.level,
        xp_into_level=progress.xp_into_level,
        xp_for_next_level=progress.xp_for_next,
        completions=completions,
        badges=badge_outs(db, list(badges)),
    )
