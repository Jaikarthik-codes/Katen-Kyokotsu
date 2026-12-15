import uuid
from datetime import date

from sqlalchemy.orm import Session

from app.models import (
    Category,
    Entry,
    Routine,
    RoutineStatus,
    RoutineType,
    ScheduleType,
    TimeOfDay,
)
from app.models.push_subscription import PushSubscription


def make_category(db: Session, **kw) -> Category:
    defaults = {"name": "Health", "color": "#22C55E", "icon": "heart", "position": 0}
    category = Category(**{**defaults, **kw})
    db.add(category)
    db.flush()
    return category


def make_routine(db: Session, **kw) -> Routine:
    defaults = {
        "name": "Meditate",
        "type": RoutineType.check,
        "schedule_type": ScheduleType.daily,
        "time_of_day": TimeOfDay.anytime,
        "start_date": date(2026, 12, 1),
        "status": RoutineStatus.active,
    }
    routine = Routine(**{**defaults, **kw})
    db.add(routine)
    db.flush()
    return routine


def make_entry(db: Session, routine: Routine, d: date, **kw) -> Entry:
    entry = Entry(routine_id=routine.id, date=d, **kw)
    db.add(entry)
    db.flush()
    return entry


def make_push_subscription(db: Session, **kw) -> PushSubscription:
    defaults = {"endpoint": f"https://push.example/{uuid.uuid4()}", "p256dh": "p", "auth": "a"}
    sub = PushSubscription(**{**defaults, **kw})
    db.add(sub)
    db.flush()
    return sub
