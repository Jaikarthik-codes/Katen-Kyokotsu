from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Entry, Routine
from app.models.enums import RoutineStatus, ScheduleType, TimeOfDay
from app.schemas.today import (
    TodayGroup,
    TodayItem,
    TodayOut,
    TodayProgress,
    WeekProgress,
)
from app.services.entries import entry_out, load_entries
from app.services.rules import (
    completions_in_week_before,
    is_active_on,
    is_completed,
    is_due,
    is_late,
    is_scheduled,
    rule_from_model,
)
from app.services.streaks import best_streak, current_streak

GROUP_ORDER = (TimeOfDay.morning, TimeOfDay.afternoon, TimeOfDay.evening, TimeOfDay.anytime)


def build_today(db: Session, d: date, week_start: int) -> TodayOut:
    with_entry = select(Entry.routine_id).where(Entry.date == d)
    # A past day also lists routines paused after it: they were active then (see is_active_on).
    active_on_d = (Routine.status == RoutineStatus.active) | (
        (Routine.status == RoutineStatus.paused) & (Routine.paused_at > d)
    )
    routines = list(
        db.scalars(
            select(Routine)
            .where(Routine.start_date <= d)
            .where(active_on_d | Routine.id.in_(with_entry))
            .order_by(Routine.position, Routine.created_at)
        )
    )
    entry_rows = {e.routine_id: e for e in db.scalars(select(Entry).where(Entry.date == d))}
    history_start = min((r.start_date for r in routines), default=d)
    history = load_entries(db, [r.id for r in routines], history_start, d)

    grouped: dict[TimeOfDay, list[TodayItem]] = {t: [] for t in GROUP_ORDER}
    goal_met: list[TodayItem] = []
    due = completed = 0
    for routine in routines:
        rule = rule_from_model(routine)
        if not is_scheduled(rule, d) and d not in history[routine.id]:
            continue
        entries = history[routine.id]
        view = entries.get(d)
        row = entry_rows.get(routine.id)
        is_tpw = rule.schedule_type == ScheduleType.times_per_week
        week_progress = None
        if is_tpw:
            before = completions_in_week_before(rule, entries, d, week_start)
            done_now = 1 if is_completed(rule, view) else 0
            week_progress = WeekProgress(done=before + done_now, target=rule.times_per_week or 0)
        item = TodayItem(
            routine=routine,  # type: ignore[arg-type]
            entry=entry_out(routine.id, d, row) if row else None,
            completed=is_completed(rule, view),
            late=is_late(rule, view),
            skipped=bool(view and view.skipped),
            streak=current_streak(rule, entries, d, week_start),
            best_streak=best_streak(rule, entries, d, week_start),
            week_progress=week_progress,
        )
        item_due = is_due(rule, entries, d, week_start)
        if is_tpw and is_active_on(rule, d) and not item.skipped and not item_due:
            goal_met.append(item)
            continue
        if item_due:
            due += 1
            if item.completed:
                completed += 1
        grouped[routine.time_of_day].append(item)

    groups = [TodayGroup(time_of_day=t, items=grouped[t]) for t in GROUP_ORDER if grouped[t]]
    percent = round(100 * completed / due) if due else 0
    return TodayOut(
        date=d,
        progress=TodayProgress(due=due, completed=completed, percent=percent),
        groups=groups,
        week_goal_met=goal_met,
    )
