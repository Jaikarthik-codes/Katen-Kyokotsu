"""The scheduled tick (spec section 10): reminders, daily summary, weekly review."""

import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.clock import Clock, local_now
from app.core.config import Settings
from app.core.errors import RateLimited
from app.models import AIReview, AppSettings, NotificationLog, Routine
from app.models.enums import NotificationKind, RoutineStatus
from app.services.ai.client import AIUnavailable, LLMClient
from app.services.ai.features import build_review_input, generate_review
from app.services.ai.usage import consume_ai_call, refund_ai_call
from app.services.app_settings import get_app_settings
from app.services.entries import load_entries
from app.services.push import PushSender, send_to_all
from app.services.rules import EntryView, is_completed, is_due, rule_from_model, week_start_for

# R19: a tick that runs late (a slow or skipped schedule) still sends, instead of dropping.
# R27: the window ends at local midnight even if 3 h have not passed: the day is over and
# Today has moved on, so a 23:30 reminder seen by a 00:10 tick is not sent (as the summary).
REMINDER_WINDOW = timedelta(hours=3)
REVIEW_EARLIEST = time(6, 0)
MAX_LEFT_NAMES = 3
# Arbitrary constant key for the advisory lock that serializes ticks' claim-and-send phase.
TICK_LOCK_KEY = 726_001

logger = logging.getLogger(__name__)


@dataclass
class TickReport:
    reminders: int
    summary: bool
    review: bool


def _recent(now: datetime, at: time, window: timedelta) -> bool:
    """True when `at` (today, local) has passed, but no more than `window` ago."""
    moment = datetime.combine(now.date(), at, tzinfo=now.tzinfo)
    return timedelta(0) <= now - moment <= window


def _logged(db: Session, kind: NotificationKind, routine_id: uuid.UUID | None, d: date) -> bool:
    """Cheap pre-check before costly work. Only `_claim` is safe against an overlapping tick."""
    stmt = select(NotificationLog.id).where(
        NotificationLog.kind == kind, NotificationLog.local_date == d
    )
    stmt = stmt.where(
        NotificationLog.routine_id.is_(None)
        if routine_id is None
        else NotificationLog.routine_id == routine_id
    )
    return db.scalar(stmt) is not None


def _claim(
    db: Session, kind: NotificationKind, routine_id: uuid.UUID | None, d: date
) -> uuid.UUID | None:
    """M2: insert the log row *before* sending, so overlapping ticks never send twice.

    Returns the new row's id, or None when another tick already holds that row. If the other
    tick has not committed yet, Postgres makes this insert wait for it instead of failing.
    """
    return db.scalar(
        insert(NotificationLog)
        .values(kind=kind, routine_id=routine_id, local_date=d)
        .on_conflict_do_nothing(constraint="uq_notification_log_kind_routine_date")
        .returning(NotificationLog.id)
    )


def _release(db: Session, claim_id: uuid.UUID) -> None:
    """Undo a claim whose send failed, so a later tick tries again."""
    db.execute(delete(NotificationLog).where(NotificationLog.id == claim_id))


def run_tick(
    db: Session,
    clock: Clock,
    settings: Settings,
    sender: PushSender | None,
    llm: LLMClient | None,
) -> TickReport:
    """Run one scheduler tick. With no `sender` nothing is pushed (the weekly review still runs)."""
    # Overlapping ticks with different eligible routines could otherwise deadlock on their
    # uncommitted claims and the push-subscription rows. Transaction-scoped (safe behind
    # PgBouncer); the commit below releases it, so the next tick sees these claims.
    db.execute(select(func.pg_advisory_xact_lock(TICK_LOCK_KEY)))
    settings_row = get_app_settings(db)
    now = local_now(clock, settings_row.timezone)
    today = now.date()
    week_start = settings_row.week_start

    routines = list(
        db.scalars(
            select(Routine)
            .where(Routine.status == RoutineStatus.active)
            .order_by(Routine.created_at, Routine.name)
        )
    )
    entries = load_entries(
        db,
        [r.id for r in routines],
        week_start_for(today, week_start),
        today,
    )

    def state(r: Routine) -> tuple[bool, bool]:
        rule = rule_from_model(r)
        by_date: dict[date, EntryView] = entries[r.id]
        return is_due(rule, by_date, today, week_start), is_completed(rule, by_date.get(today))

    reminders = 0
    if sender is not None and settings_row.reminders_enabled:
        for r in routines:
            if r.reminder_time is None or not _recent(now, r.reminder_time, REMINDER_WINDOW):
                continue
            due, completed = state(r)
            if not due or completed:
                continue
            claim = _claim(db, NotificationKind.routine_reminder, r.id, today)
            if claim is None:
                continue
            payload = {
                "title": r.name,
                "body": f"Time for {r.name}",
                "url": "/",
                "tag": f"routine-{r.id}",
            }
            if send_to_all(db, sender, payload).sent > 0:
                reminders += 1
            else:
                _release(db, claim)

    summary = False
    summary_time = settings_row.daily_summary_time
    # R19: once its time has passed, the summary may go out late, until the day ends.
    if (
        sender is not None
        and summary_time is not None
        and now.time() >= summary_time
        and (claim := _claim(db, NotificationKind.daily_summary, None, today)) is not None
    ):
        due_routines = [r for r in routines if state(r)[0]]
        left = [r.name for r in due_routines if not state(r)[1]]
        body = f"You completed {len(due_routines) - len(left)} of {len(due_routines)} today."
        if left:
            body += f" Left: {', '.join(left[:MAX_LEFT_NAMES])}."
        payload = {"title": "Daily summary", "body": body, "url": "/", "tag": "daily-summary"}
        if send_to_all(db, sender, payload).sent > 0:
            summary = True
        else:
            _release(db, claim)

    # Exception to "services only flush": the pushes above are irreversible, so persist their
    # log rows before the slow LLM call below can time out and roll them back.
    db.commit()

    review = False
    if llm is not None and now.time() >= REVIEW_EARLIEST:
        period_start = week_start_for(today, week_start) - timedelta(days=7)
        review = _weekly_review(db, settings, settings_row, sender, llm, today, period_start)

    return TickReport(reminders=reminders, summary=summary, review=review)


def _weekly_review(
    db: Session,
    settings: Settings,
    settings_row: AppSettings,
    sender: PushSender | None,
    llm: LLMClient,
    today: date,
    period_start: date,
) -> bool:
    """Generate last week's review once. True only when this tick generated it."""
    if _logged(db, NotificationKind.weekly_review, None, period_start) or (
        db.scalar(select(AIReview.id).where(AIReview.period_start == period_start)) is not None
    ):
        return False
    data = build_review_input(db, period_start, settings_row)
    if not data.routines:
        return False  # M3: nothing was due that week, so there is nothing to review
    claim = _claim(db, NotificationKind.weekly_review, None, period_start)
    if claim is None:
        return False  # an overlapping tick generated it
    try:
        consume_ai_call(db, today, settings.ai_daily_cap)
        generate_review(db, llm, period_start, settings_row, settings.ai_model, data=data)
    except RateLimited:
        _release(db, claim)
        logger.info("Weekly review for %s waits: the daily AI cap is reached", period_start)
        return False
    except AIUnavailable as exc:
        # R20: refund only what the gateway did not bill; a billed failure stays
        # counted, so retries on later ticks are bounded by the daily cap.
        if not exc.billable:
            refund_ai_call(db, today)
        _release(db, claim)
        logger.warning("Weekly review for %s failed, a later tick retries: %s", period_start, exc)
        return False
    if sender is not None:
        send_to_all(
            db,
            sender,
            {
                "title": "Your weekly review is ready",
                "body": "Open the coach to read it.",
                "url": "/coach",
                "tag": "weekly-review",
            },
        )
    return True
