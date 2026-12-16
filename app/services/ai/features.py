from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import AIReview, AppSettings, JournalEntry, Routine
from app.models.enums import RoutineStatus
from app.schemas.ai import RoutineDraft
from app.schemas.routine import validate_routine_fields
from app.services.ai import prompts
from app.services.ai.client import LLMClient
from app.services.entries import load_entries
from app.services.rules import rule_from_model, week_start_for
from app.services.stats import EXTREMES_DAYS, day_stats, weekday_extremes
from app.services.streaks import current_streak

REVIEW_MAX_CHARS = 1200
PLAN_MIN, PLAN_MAX = 3, 6
# Headroom for every feature: adaptive thinking tokens count toward max_tokens.
MAX_TOKENS = 4000


class AIUnparseable(AppError):
    """422 ai_unparseable: the model answered, so the call was billed, but not usably."""

    billable = True

    def __init__(self, message: str = "The AI reply could not be understood. Try again.") -> None:
        super().__init__(422, "ai_unparseable", message)


def parse_draft(data: Any) -> RoutineDraft:
    """Validate one model-produced draft; anything invalid becomes 422 ai_unparseable."""
    try:
        draft = RoutineDraft.model_validate(data)
        validate_routine_fields(draft.model_dump())
    except (ValidationError, AppError, ValueError, TypeError) as exc:
        raise AIUnparseable() from exc
    return draft


def quick_add(llm: LLMClient, text: str, category_names: list[str]) -> RoutineDraft:
    data = llm.generate_json(
        system=prompts.QUICK_ADD_SYSTEM,
        user=prompts.quick_add_user(text, category_names),
        schema=prompts.routine_draft_schema(),
        max_tokens=MAX_TOKENS,
    )
    return parse_draft(data)


def plan_for_goal(llm: LLMClient, goal: str) -> list[RoutineDraft]:
    data = llm.generate_json(
        system=prompts.PLAN_SYSTEM,
        user=prompts.plan_user(goal),
        schema=prompts.plan_schema(),
        max_tokens=MAX_TOKENS,
    )
    drafts = data.get("drafts") if isinstance(data, dict) else None
    if not isinstance(drafts, list) or not PLAN_MIN <= len(drafts) <= PLAN_MAX:
        raise AIUnparseable()
    return [parse_draft(d) for d in drafts]


@dataclass
class WeeklyReviewInput:
    """Aggregates only. Never journal notes."""

    period_start: date
    period_end: date
    overall_percent: int
    routines: list[dict[str, Any]]  # {name, percent, streak}
    best_weekday: int | None
    worst_weekday: int | None
    avg_mood: float | None
    avg_energy: float | None
    avg_sleep: float | None


def _avg(v: Decimal | float | None) -> float | None:
    return None if v is None else round(float(v), 1)


def build_review_input(
    db: Session, period_start: date, settings_row: AppSettings
) -> WeeklyReviewInput:
    week_start = settings_row.week_start
    period_end = period_start + timedelta(days=6)
    routines = list(
        db.scalars(
            select(Routine)
            .where(Routine.status != RoutineStatus.archived, Routine.start_date <= period_end)
            .order_by(Routine.position, Routine.created_at)
        )
    )
    rules = {r.id: rule_from_model(r) for r in routines}
    first = min(
        [week_start_for(period_end - timedelta(days=EXTREMES_DAYS - 1), week_start)]
        + [r.start_date for r in rules.values()]
    )
    entries = load_entries(db, list(rules), first, period_end)

    per_routine: list[dict[str, Any]] = []
    for r in routines:
        week = day_stats(
            {r.id: rules[r.id]}, {r.id: entries[r.id]}, period_start, period_end, week_start
        )
        due = sum(s.due for s in week)
        if due == 0:
            continue  # nothing due (e.g. paused all week): leave it out rather than say 0%
        done = sum(s.completed for s in week)
        per_routine.append(
            {
                "name": r.name,
                "percent": round(100 * done / due) if due else 0,
                "streak": current_streak(rules[r.id], entries[r.id], period_end, week_start),
            }
        )

    week_all = day_stats(rules, entries, period_start, period_end, week_start)
    due = sum(s.due for s in week_all)
    done = sum(s.completed for s in week_all)
    window = day_stats(
        rules, entries, period_end - timedelta(days=EXTREMES_DAYS - 1), period_end, week_start
    )
    best, worst = weekday_extremes(window)

    mood, energy, sleep = db.execute(
        select(
            func.avg(JournalEntry.mood),
            func.avg(JournalEntry.energy),
            func.avg(JournalEntry.sleep_hours),
        ).where(JournalEntry.date >= period_start, JournalEntry.date <= period_end)
    ).one()
    return WeeklyReviewInput(
        period_start=period_start,
        period_end=period_end,
        overall_percent=round(100 * done / due) if due else 0,
        routines=per_routine,
        best_weekday=best,
        worst_weekday=worst,
        avg_mood=_avg(mood),
        avg_energy=_avg(energy),
        avg_sleep=_avg(sleep),
    )


def generate_review(
    db: Session,
    llm: LLMClient,
    period_start: date,
    settings_row: AppSettings,
    model: str,
    data: WeeklyReviewInput | None = None,
) -> AIReview:
    """Generate (or regenerate) the review for the week starting `period_start`.

    Does not consume the daily AI cap; callers do that first. Pass `data` when it was already
    built from `build_review_input` for the same week, to skip building it again.
    """
    if data is None:
        data = build_review_input(db, period_start, settings_row)
    text = llm.generate_text(
        system=prompts.REVIEW_SYSTEM, user=prompts.review_user(data), max_tokens=MAX_TOKENS
    )
    content = text.strip()[:REVIEW_MAX_CHARS]
    stats = asdict(data)
    stats["period_start"] = data.period_start.isoformat()
    stats["period_end"] = data.period_end.isoformat()

    review = db.scalar(select(AIReview).where(AIReview.period_start == period_start))
    if review is None:
        review = AIReview(period_start=period_start)
        db.add(review)
    review.period_end = data.period_end
    review.content = content
    review.model = model
    review.stats = stats
    db.flush()
    return review
