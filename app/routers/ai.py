from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock, local_today
from app.core.config import Settings, get_settings
from app.core.errors import BadRequest
from app.db.session import get_db
from app.deps import require_device
from app.models import AIReview, Category
from app.schemas.ai import (
    GenerateReviewIn,
    PlanIn,
    PlanOut,
    QuickAddIn,
    ReviewOut,
    RoutineDraft,
)
from app.services.ai.client import AIUnavailable, LLMClient, get_llm_client
from app.services.ai.features import AIUnparseable, generate_review, plan_for_goal, quick_add
from app.services.ai.usage import consume_ai_call
from app.services.app_settings import get_app_settings
from app.services.rules import week_start_for

router = APIRouter(prefix="/ai", tags=["ai"], dependencies=[Depends(require_device)])

MAX_REVIEWS = 52


def _consume(db: Session, clock: Clock, settings: Settings):
    settings_row = get_app_settings(db)
    today = local_today(clock, settings_row.timezone)
    consume_ai_call(db, today, settings.ai_daily_cap)
    return settings_row, today


@contextmanager
def _count_billable_failures(db: Session) -> Iterator[None]:
    """R20: a failed AI call stays counted when the gateway billed it, so commit the consumed
    call before the error response; otherwise the request's rollback refunds it."""
    try:
        yield
    except (AIUnavailable, AIUnparseable) as exc:
        if exc.billable:
            db.commit()
        raise


@router.post("/quick-add", response_model=RoutineDraft)
def quick_add_route(
    body: QuickAddIn,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_settings),
    llm: LLMClient = Depends(get_llm_client),
) -> RoutineDraft:
    _consume(db, clock, settings)
    names = list(db.scalars(select(Category.name).order_by(Category.position)))
    with _count_billable_failures(db):
        draft = quick_add(llm, body.text, names)
    db.commit()
    return draft


@router.post("/plan", response_model=PlanOut)
def plan_route(
    body: PlanIn,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_settings),
    llm: LLMClient = Depends(get_llm_client),
) -> PlanOut:
    _consume(db, clock, settings)
    with _count_billable_failures(db):
        drafts = plan_for_goal(llm, body.goal)
    db.commit()
    return PlanOut(drafts=drafts)


@router.get("/reviews", response_model=list[ReviewOut])
def list_reviews(db: Session = Depends(get_db)) -> list[AIReview]:
    return list(
        db.scalars(select(AIReview).order_by(AIReview.period_start.desc()).limit(MAX_REVIEWS))
    )


@router.post("/reviews/generate", response_model=ReviewOut)
def generate_review_route(
    body: GenerateReviewIn,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_settings),
    llm: LLMClient = Depends(get_llm_client),
) -> AIReview:
    settings_row, today = _consume(db, clock, settings)
    week_start = settings_row.week_start
    if body.period_start is None:
        start = week_start_for(today, week_start) - timedelta(days=7)
    else:
        start = week_start_for(body.period_start, week_start)
    if start + timedelta(days=6) >= today:
        raise BadRequest(code="invalid_date", message="That week is not complete yet.")
    with _count_billable_failures(db):
        review = generate_review(db, llm, start, settings_row, settings.ai_model)
    db.commit()
    return review
