"""The scheduled tick (spec section 10): reminders, daily summary, weekly review."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import Clock, local_now
from app.core.config import Settings
from app.core.errors import RateLimited
from app.models import AIReview, NotificationLog, Routine
from app.models.enums import NotificationKind, RoutineStatus
from app.services.ai.client import AIUnavailable, LLMClient
from app.services.ai.features import generate_review
from app.services.ai.usage import consume_ai_call, refund_ai_call
from app.services.app_settings import get_app_settings
from app.services.entries import load_entries
from app.services.push import PushSender, send_to_all
from app.services.rules import EntryView, is_completed, is_due, rule_from_model, week_start_for

REMINDER_WINDOW = timedelta(minutes=60)
SUMMARY_WINDOW = timedelta(hours=3)
REVIEW_EARLIEST = time(6, 0)
MAX_LEFT_NAMES = 3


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
    stmt = select(NotificationLog.id).where(
        NotificationLog.kind == kind, NotificationLog.local_date == d
    )
    stmt = stmt.where(
        NotificationLog.routine_id.is_(None)
        if routine_id is None
        else NotificationLog.routine_id == routine_id
    )
    return db.scalar(stmt) is not None


def _log(db: Session, kind: NotificationKind, routine_id: uuid.UUID | None, d: date) -> None:
    db.add(NotificationLog(kind=kind, routine_id=routine_id, local_date=d))
    db.flush()


def run_tick(
    db: Session,
    clock: Clock,
    settings: Settings,
    sender: PushSender | None,
    llm: LLMClient | None,
) -> TickReport:
    """Run one scheduler tick. With no `sender` nothing is pushed (the weekly review still runs)."""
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
            if _logged(db, NotificationKind.routine_reminder, r.id, today):
                continue
            payload = {
                "title": r.name,
                "body": f"Time for {r.name}",
                "url": "/",
                "tag": f"routine-{r.id}",
            }
            if send_to_all(db, sender, payload).sent > 0:
                _log(db, NotificationKind.routine_reminder, r.id, today)
                reminders += 1

    summary = False
    summary_time = settings_row.daily_summary_time
    if (
        sender is not None
        and summary_time is not None
        and _recent(now, summary_time, SUMMARY_WINDOW)
        and not _logged(db, NotificationKind.daily_summary, None, today)
    ):
        due_routines = [r for r in routines if state(r)[0]]
        left = [r.name for r in due_routines if not state(r)[1]]
        body = f"You completed {len(due_routines) - len(left)} of {len(due_routines)} today."
        if left:
            body += f" Left: {', '.join(left[:MAX_LEFT_NAMES])}."
        payload = {"title": "Daily summary", "body": body, "url": "/", "tag": "daily-summary"}
        if send_to_all(db, sender, payload).sent > 0:
            _log(db, NotificationKind.daily_summary, None, today)
            summary = True

    # Exception to "services only flush": the pushes above are irreversible, so persist their
    # log rows before the slow LLM call below can time out and roll them back.
    db.commit()

    review = False
    if llm is not None and now.time() >= REVIEW_EARLIEST:
        period_start = week_start_for(today, week_start) - timedelta(days=7)
        if not _logged(db, NotificationKind.weekly_review, None, period_start) and (
            db.scalar(select(AIReview.id).where(AIReview.period_start == period_start)) is None
        ):
            try:
                consume_ai_call(db, today, settings.ai_daily_cap)
                generate_review(db, llm, period_start, settings_row, settings.ai_model)
            except RateLimited:
                pass
            except AIUnavailable as exc:
                # R20: refund only what the gateway did not bill; a billed failure stays
                # counted, so retries on later ticks are bounded by the daily cap.
                if not exc.billable:
                    refund_ai_call(db, today)
            else:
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
                _log(db, NotificationKind.weekly_review, None, period_start)
                review = True

    return TickReport(reminders=reminders, summary=summary, review=review)
