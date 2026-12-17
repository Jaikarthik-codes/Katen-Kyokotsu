import logging
import threading
from datetime import UTC, date, datetime, time

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from app.core.errors import RateLimited
from app.models import AIReview, AIUsage, NotificationLog
from app.models.enums import NotificationKind
from app.services.ai import client as ai_client
from app.services.app_settings import get_app_settings
from app.services import reminders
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
    make_routine(db, name="Old", reminder_time=time(6, 30))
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


def test_failed_summary_send_is_retried_next_tick(db, clock):
    make_routine(db, name="Gym")
    sub = make_push_subscription(db)
    clock.set(datetime(2026, 12, 14, 16, 5, tzinfo=UTC))  # 21:35 IST, summary at 21:30
    failing = FakePushSender({sub.endpoint: "failed"})
    assert run_tick(db, clock, test_settings(), failing, None).summary is False
    assert db.scalar(select(func.count()).select_from(NotificationLog)) == 0
    assert run_tick(db, clock, test_settings(), FakePushSender(), None).summary is True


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
    make_routine(db)
    clock.set(datetime(2026, 12, 13, 23, 59, tzinfo=UTC))  # Dec 14 05:29 IST
    llm = FakeLLMClient(text_replies=["x"])
    assert run_tick(db, clock, test_settings(), FakePushSender(), llm).review is False
    assert llm.calls == []


def test_weekly_review_skipped_when_rate_limited(db, clock, monkeypatch, caplog):
    def boom(*a, **k):
        raise RateLimited(code="ai_daily_limit", message="x")

    make_routine(db)
    monkeypatch.setattr("app.services.reminders.consume_ai_call", boom)
    llm = FakeLLMClient(text_replies=["x"])
    with caplog.at_level(logging.INFO, logger="app.services.reminders"):
        assert run_tick(db, clock, test_settings(), FakePushSender(), llm).review is False
    assert llm.calls == []
    assert db.scalar(select(func.count()).select_from(NotificationLog)) == 0
    assert any("cap" in r.getMessage() for r in caplog.records)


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


# --- R19: late, not dropped ------------------------------------------------------------------


def test_reminder_up_to_three_hours_late_is_sent(db, clock):
    make_routine(db, reminder_time=time(7, 1))  # 2 h 59 m before the 10:00 tick
    make_push_subscription(db)
    assert run_tick(db, clock, test_settings(), FakePushSender(), None).reminders == 1


def test_reminder_more_than_three_hours_late_is_dropped(db, clock):
    make_routine(db, reminder_time=time(6, 59))  # 3 h 1 m late
    make_push_subscription(db)
    assert run_tick(db, clock, test_settings(), FakePushSender(), None).reminders == 0


def test_reminder_window_ends_at_midnight(db, clock):
    make_routine(db, reminder_time=time(23, 30))
    make_push_subscription(db)
    clock.set(datetime(2026, 12, 14, 18, 40, tzinfo=UTC))  # 00:10 IST on Dec 15
    assert run_tick(db, clock, test_settings(), FakePushSender(), None).reminders == 0


def test_daily_summary_is_sent_late_until_midnight(db, clock):
    get_app_settings(db).daily_summary_time = time(18, 0)
    make_routine(db, name="Gym")
    make_push_subscription(db)
    clock.set(datetime(2026, 12, 14, 18, 20, tzinfo=UTC))  # 23:50 IST
    assert run_tick(db, clock, test_settings(), FakePushSender(), None).summary is True


def test_daily_summary_window_ends_at_midnight(db, clock):
    get_app_settings(db).daily_summary_time = time(18, 0)
    make_routine(db, name="Gym")
    make_push_subscription(db)
    clock.set(datetime(2026, 12, 14, 18, 40, tzinfo=UTC))  # 00:10 IST on Dec 15
    assert run_tick(db, clock, test_settings(), FakePushSender(), None).summary is False


# --- M3: nothing due, nothing to review ------------------------------------------------------


def test_no_review_or_ai_call_for_a_week_with_nothing_due(db, clock):
    make_routine(db, start_date=date(2026, 12, 14))  # starts after last week
    llm = FakeLLMClient(text_replies=["x"])
    assert run_tick(db, clock, test_settings(), None, llm).review is False
    assert llm.calls == []
    assert db.scalar(select(func.count()).select_from(AIUsage)) == 0


def test_review_failure_is_logged_and_retried(db, clock, caplog):
    make_routine(db)
    with caplog.at_level(logging.WARNING, logger="app.services.reminders"):
        assert run_tick(db, clock, test_settings(), None, _UnavailableLLM()).review is False
    assert any("2026-12-07" in r.getMessage() for r in caplog.records)
    llm = FakeLLMClient(text_replies=["Went well: a"])
    assert run_tick(db, clock, test_settings(), None, llm).review is True


# --- M2: overlapping ticks -------------------------------------------------------------------


@pytest.fixture
def committed(db_engine):
    """Sessions whose work is really committed (overlapping ticks need two transactions)."""
    sessions: list[Session] = []

    def make() -> Session:
        session = Session(db_engine, expire_on_commit=False)
        sessions.append(session)
        return session

    yield make
    for session in sessions:
        session.close()
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE notification_log, push_subscriptions, routines, app_settings, "
                "ai_reviews, ai_usage CASCADE"
            )
        )


def test_overlapping_ticks_send_a_reminder_once_and_never_fail(committed, clock):
    setup = committed()
    get_app_settings(setup)
    make_routine(setup, reminder_time=time(9, 45))
    make_push_subscription(setup)
    setup.commit()

    first_is_sending, release_first = threading.Event(), threading.Event()

    class SlowSender(FakePushSender):
        def send(self, sub, payload):
            first_is_sending.set()
            release_first.wait(timeout=10)
            return super().send(sub, payload)

    senders = {"first": SlowSender(), "second": FakePushSender()}
    reports, errors = {}, {}

    def tick(name: str) -> None:
        session = committed()
        try:
            reports[name] = run_tick(session, clock, test_settings(), senders[name], None)
            session.commit()
        except Exception as exc:  # reported by the asserts below
            errors[name] = exc
            session.rollback()

    first = threading.Thread(target=tick, args=("first",))
    second = threading.Thread(target=tick, args=("second",))
    first.start()
    try:
        assert first_is_sending.wait(timeout=10)
        second.start()
        second.join(timeout=1)  # the second tick now waits for the first one's claim
    finally:
        release_first.set()
        first.join(timeout=10)
        second.join(timeout=10)
    assert errors == {}
    assert len(senders["first"].sent) + len(senders["second"].sent) == 1
    assert reports["first"].reminders + reports["second"].reminders == 1


def test_overlapping_ticks_with_different_eligible_routines_do_not_deadlock(
    committed, monkeypatch
):
    """Minor 1: tick A still sees R0 (exactly 3 h late), tick B (1 s later) does not."""
    setup = committed()
    get_app_settings(setup)
    r0 = make_routine(setup, name="R0", reminder_time=time(7, 0))
    r1 = make_routine(setup, name="R1", reminder_time=time(9, 45))
    make_push_subscription(setup)
    setup.commit()
    r1_id = r1.id
    assert r0.id != r1_id

    first_before_r1_claim, release_first = threading.Event(), threading.Event()
    real_claim = reminders._claim

    def pausing_claim(db, kind, routine_id, d):
        if threading.current_thread().name == "first" and routine_id == r1_id:
            first_before_r1_claim.set()
            release_first.wait(timeout=10)
        return real_claim(db, kind, routine_id, d)

    monkeypatch.setattr(reminders, "_claim", pausing_claim)
    clocks = {
        "first": FixedClock(datetime(2026, 12, 14, 4, 30, tzinfo=UTC)),  # 10:00:00 IST
        "second": FixedClock(datetime(2026, 12, 14, 4, 30, 1, tzinfo=UTC)),  # 10:00:01 IST
    }
    senders = {"first": FakePushSender(), "second": FakePushSender()}
    errors: dict[str, Exception] = {}

    def tick(name: str) -> None:
        session = committed()
        try:
            run_tick(session, clocks[name], test_settings(), senders[name], None)
            session.commit()
        except Exception as exc:  # reported by the asserts below
            errors[name] = exc
            session.rollback()

    first = threading.Thread(target=tick, args=("first",), name="first")
    second = threading.Thread(target=tick, args=("second",), name="second")
    first.start()
    try:
        assert first_before_r1_claim.wait(timeout=10)
        second.start()
        second.join(timeout=1)  # without the lock it claims R1 now; with it, it waits for A
    finally:
        release_first.set()
        first.join(timeout=10)
        second.join(timeout=10)
    assert errors == {}
    tags = [p["tag"] for s in senders.values() for _, p in s.sent]
    assert sorted(tags) == sorted([f"routine-{r0.id}", f"routine-{r1_id}"])


def test_overlapping_ticks_generate_the_weekly_review_once(committed, db_engine, clock):
    setup = committed()
    get_app_settings(setup)
    make_routine(setup, name="Gym")
    setup.commit()

    first_is_generating, release_first = threading.Event(), threading.Event()

    class SlowLLM(FakeLLMClient):
        def generate_text(self, **kwargs):
            first_is_generating.set()
            release_first.wait(timeout=10)
            return super().generate_text(**kwargs)

    llms = {
        "first": SlowLLM(text_replies=["Went well: a"]),
        "second": FakeLLMClient(text_replies=["Went well: b"]),
    }
    errors: dict[str, Exception] = {}

    def tick(name: str) -> None:
        session = committed()
        try:
            run_tick(session, clock, test_settings(), None, llms[name])
            session.commit()
        except Exception as exc:  # reported by the asserts below
            errors[name] = exc
            session.rollback()

    first = threading.Thread(target=tick, args=("first",))
    second = threading.Thread(target=tick, args=("second",))
    first.start()
    try:
        assert first_is_generating.wait(timeout=10)
        second.start()
        second.join(timeout=1)  # its claim waits for the first tick's uncommitted claim
    finally:
        release_first.set()
        first.join(timeout=10)
        second.join(timeout=10)
    assert errors == {}
    assert len(llms["first"].calls) + len(llms["second"].calls) == 1
    with Session(db_engine) as check:
        assert check.scalar(select(func.count()).select_from(AIReview)) == 1
        assert (
            check.scalar(
                select(func.count())
                .select_from(NotificationLog)
                .where(NotificationLog.kind == NotificationKind.weekly_review)
            )
            == 1
        )
        assert check.scalar(select(AIUsage.calls)) == 1
