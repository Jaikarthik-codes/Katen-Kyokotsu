from datetime import UTC, date, datetime, time

import pytest
from sqlalchemy import func, select

from app.core.errors import RateLimited
from app.models import AIReview, AIUsage, NotificationLog
from app.models.enums import NotificationKind
from app.services.ai import client as ai_client
from app.services.reminders import run_tick
from tests.conftest import test_settings
from tests.factories import make_entry, make_push_subscription, make_routine
from tests.fakes import FakeLLMClient, FakePushSender


def test_reminder_sent_once(db, clock):  # Review Focus 3
    make_routine(db, reminder_time=time(9, 45))
    make_push_subscription(db)
    fake = FakePushSender()
    rep1 = run_tick(db, clock, test_settings(), fake, None)  # clock = 10:00 IST
    rep2 = run_tick(db, clock, test_settings(), fake, None)
    assert (rep1.reminders, rep2.reminders) == (1, 0) and len(fake.sent) == 1
    payload = fake.sent[0][1]
    assert payload["title"] == "Meditate" and payload["body"] == "Time for Meditate"
    assert payload["url"] == "/" and payload["tag"].startswith("routine-")


def test_no_reminder_when_done_or_too_old(db, clock):
    done = make_routine(db, name="Done", reminder_time=time(9, 30))
    make_entry(db, done, date(2026, 12, 14), done=True)
    make_routine(db, name="Old", reminder_time=time(8, 30))
    make_push_subscription(db)
    assert run_tick(db, clock, test_settings(), FakePushSender(), None).reminders == 0


def test_no_reminder_for_future_skipped_or_disabled(db, clock):
    make_routine(db, name="Later", reminder_time=time(10, 30))
    skipped = make_routine(db, name="Skipped", reminder_time=time(9, 45))
    make_entry(db, skipped, date(2026, 12, 14), skipped=True)
    make_routine(db, name="NoTime")
    make_push_subscription(db)
    assert run_tick(db, clock, test_settings(), FakePushSender(), None).reminders == 0


def test_reminders_disabled(db, clock):
    from app.services.app_settings import get_app_settings

    get_app_settings(db).reminders_enabled = False
    make_routine(db, reminder_time=time(9, 45))
    make_push_subscription(db)
    fake = FakePushSender()
    assert run_tick(db, clock, test_settings(), fake, None).reminders == 0
    assert fake.sent == []


def test_failed_send_is_retried_next_tick(db, clock):
    make_routine(db, reminder_time=time(9, 45))
    sub = make_push_subscription(db)
    failing = FakePushSender({sub.endpoint: "failed"})
    assert run_tick(db, clock, test_settings(), failing, None).reminders == 0
    assert run_tick(db, clock, test_settings(), FakePushSender(), None).reminders == 1


def test_no_sender_skips_push(db, clock):
    make_routine(db, reminder_time=time(9, 45))
    make_push_subscription(db)
    rep = run_tick(db, clock, test_settings(), None, None)
    assert (rep.reminders, rep.summary, rep.review) == (0, False, False)


def test_daily_summary(db, clock):
    make_routine(db, name="Gym")
    make_push_subscription(db)
    clock.set(datetime(2026, 12, 14, 16, 5, tzinfo=UTC))  # 21:35 IST, summary at 21:30
    fake = FakePushSender()
    assert run_tick(db, clock, test_settings(), fake, None).summary is True
    assert fake.sent[0][1]["body"] == "You completed 0 of 1 today. Left: Gym."
    assert fake.sent[0][1]["tag"] == "daily-summary"
    assert run_tick(db, clock, test_settings(), fake, None).summary is False


def test_daily_summary_all_done_and_window(db, clock):
    r = make_routine(db, name="Gym")
    make_entry(db, r, date(2026, 12, 14), done=True)
    make_push_subscription(db)
    clock.set(datetime(2026, 12, 14, 16, 5, tzinfo=UTC))
    fake = FakePushSender()
    run_tick(db, clock, test_settings(), fake, None)
    assert fake.sent[0][1]["body"] == "You completed 1 of 1 today."
    clock.set(datetime(2026, 12, 14, 20, 0, tzinfo=UTC))  # 01:30 next day IST? too late
    late = FakePushSender()
    assert run_tick(db, clock, test_settings(), late, None).summary is False


def test_daily_summary_lists_at_most_three(db, clock):
    for n in "ABCDE":
        make_routine(db, name=n)
    make_push_subscription(db)
    clock.set(datetime(2026, 12, 14, 16, 5, tzinfo=UTC))
    fake = FakePushSender()
    run_tick(db, clock, test_settings(), fake, None)
    assert fake.sent[0][1]["body"] == "You completed 0 of 5 today. Left: A, B, C."


def test_weekly_review_generated_once(db, clock):
    make_routine(db, start_date=date(2026, 12, 1))
    make_push_subscription(db)
    llm = FakeLLMClient(text_replies=["Went well: a\nSlipped: b\nOne suggestion: c"])
    fake = FakePushSender()
    assert run_tick(db, clock, test_settings(), fake, llm).review is True
    assert run_tick(db, clock, test_settings(), FakePushSender(), llm).review is False
    review = db.scalar(select(AIReview))
    assert review.period_start == date(2026, 12, 7)
    assert fake.sent[-1][1]["title"] == "Your weekly review is ready"
    assert fake.sent[-1][1]["url"] == "/coach"
    log = db.scalar(
        select(func.count())
        .select_from(NotificationLog)
        .where(NotificationLog.kind == NotificationKind.weekly_review)
    )
    assert log == 1


def test_weekly_review_not_before_six(db, clock):
    clock.set(datetime(2026, 12, 13, 23, 59, tzinfo=UTC))  # Dec 14 05:29 IST
    llm = FakeLLMClient(text_replies=["x"])
    assert run_tick(db, clock, test_settings(), FakePushSender(), llm).review is False
    assert llm.calls == []


def test_weekly_review_skipped_when_rate_limited(db, clock, monkeypatch):
    def boom(*a, **k):
        raise RateLimited(code="ai_daily_limit", message="x")

    monkeypatch.setattr("app.services.reminders.consume_ai_call", boom)
    llm = FakeLLMClient(text_replies=["x"])
    assert run_tick(db, clock, test_settings(), FakePushSender(), llm).review is False
    assert llm.calls == []


class _UnavailableLLM:
    def __init__(self, *, billable: bool = False) -> None:
        self.billable = billable
        self.calls = 0

    def generate_text(self, **kw):
        self.calls += 1
        raise ai_client.AIUnavailable(billable=self.billable)


def test_reminder_logs_survive_crash_in_review_phase(db, clock, monkeypatch):
    make_routine(db, reminder_time=time(9, 45))
    make_push_subscription(db)
    commits = []
    real_commit = db.commit
    monkeypatch.setattr(db, "commit", lambda: (commits.append(1), real_commit())[1])

    class CrashingLLM:
        def generate_text(self, **kw):
            assert commits, "reminder log rows must be committed before the LLM call"
            raise RuntimeError("boom")

    fake = FakePushSender()
    with pytest.raises(RuntimeError):
        run_tick(db, clock, test_settings(), fake, CrashingLLM())
    db.rollback()  # what a dying request does to uncommitted work
    assert run_tick(db, clock, test_settings(), fake, None).reminders == 0
    assert len(fake.sent) == 1


def test_ai_outage_refunds_the_daily_call(db, clock):
    make_routine(db)
    assert run_tick(db, clock, test_settings(), None, _UnavailableLLM()).review is False
    assert db.scalar(select(func.coalesce(func.sum(AIUsage.calls), 0))) == 0
    assert db.scalar(select(func.count()).select_from(NotificationLog)) == 0


def test_billable_ai_failure_keeps_the_daily_call(db, clock):
    # R20: the gateway billed it, so it stays counted; retries are bounded by the daily cap.
    make_routine(db)
    llm = _UnavailableLLM(billable=True)
    assert run_tick(db, clock, test_settings(ai_daily_cap=2), None, llm).review is False
    assert db.scalar(select(AIUsage.calls)) == 1
    assert db.scalar(select(func.count()).select_from(NotificationLog)) == 0
    for _ in range(3):
        run_tick(db, clock, test_settings(ai_daily_cap=2), None, llm)
    assert llm.calls == 2 and db.scalar(select(AIUsage.calls)) == 2
