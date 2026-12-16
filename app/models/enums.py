from enum import StrEnum


class RoutineType(StrEnum):
    check = "check"
    count = "count"
    duration = "duration"
    time = "time"


class TimeOfDay(StrEnum):
    morning = "morning"
    afternoon = "afternoon"
    evening = "evening"
    anytime = "anytime"


class ScheduleType(StrEnum):
    daily = "daily"
    weekdays = "weekdays"
    times_per_week = "times_per_week"


class RoutineStatus(StrEnum):
    active = "active"
    paused = "paused"
    archived = "archived"


class SkipReason(StrEnum):
    sick = "sick"
    travel = "travel"
    rest = "rest"
    paused = "paused"
    other = "other"


class NotificationKind(StrEnum):
    routine_reminder = "routine_reminder"
    daily_summary = "daily_summary"
    weekly_review = "weekly_review"
