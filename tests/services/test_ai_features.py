from datetime import date

import pytest

from app.core.errors import AppError, RateLimited
from app.models import AIReview, AIUsage, JournalEntry, RoutineStatus
from app.services.ai import usage
from app.services.ai.features import (
    build_review_input,
    generate_review,
    plan_for_goal,
    quick_add,
)
from app.services.ai.usage import consume_ai_call
from app.services.app_settings import get_app_settings
from tests.factories import make_entry, make_routine
from tests.fakes import FakeLLMClient

REVIEW = "Went well: ...\nSlipped: ...\nOne suggestion: ..."
D = date(2026, 12, 14)


def test_review_input_excludes_journal_notes(db):
    db.add(JournalEntry(date=date(2026, 12, 8), mood=4, note="SECRET-NOTE"))
    db.flush()
    fake = FakeLLMClient(text_replies=[REVIEW])
    generate_review(db, fake, date(2026, 12, 7), get_app_settings(db), "m")
    assert "SECRET-NOTE" not in fake.calls[0][1]


def test_review_prompt_has_aggregates(db):
    r = make_routine(db, name="Meditate")
    for day in (7, 8, 9):
        make_entry(db, r, date(2026, 12, day), done=True)
    db.add(JournalEntry(date=date(2026, 12, 8), mood=4, energy=2))
    db.flush()
    fake = FakeLLMClient(text_replies=[REVIEW])
    generate_review(db, fake, date(2026, 12, 7), get_app_settings(db), "m")
    user = fake.calls[0][1]
    assert "Meditate" in user and "43%" in user and "mood" in user.lower()


def test_review_input_treats_paused_days_as_skipped(db):
    r = make_routine(db, name="Meditate", status=RoutineStatus.paused, paused_at=date(2026, 12, 10))
    for day in (7, 8, 9):
        make_entry(db, r, date(2026, 12, day), done=True)
    make_routine(db, name="Gym", status=RoutineStatus.paused, paused_at=date(2026, 12, 3))
    data = build_review_input(db, date(2026, 12, 7), get_app_settings(db))
    assert data.overall_percent == 100
    # Gym had nothing due all week, so it is left out rather than reported as 0%.
    assert data.routines == [{"name": "Meditate", "percent": 100, "streak": 3}]


def test_generate_review_upserts_and_truncates(db):
    s = get_app_settings(db)
    fake = FakeLLMClient(text_replies=["x" * 2000, REVIEW])
    a = generate_review(db, fake, date(2026, 12, 7), s, "m1")
    assert len(a.content) <= 1200
    b = generate_review(db, fake, date(2026, 12, 7), s, "m2")
    assert a.id == b.id and b.content == REVIEW and b.model == "m2"
    assert db.query(AIReview).count() == 1


def test_consume_ai_call(db):
    consume_ai_call(db, D, 2)
    consume_ai_call(db, D, 2)
    assert db.query(AIUsage).one().calls == 2
    with pytest.raises(RateLimited) as e:
        consume_ai_call(db, D, 2)
    assert e.value.code == "ai_daily_limit"


def test_refund_gives_back_one_call_but_never_goes_negative(db):
    consume_ai_call(db, D, 2)
    consume_ai_call(db, D, 2)
    usage.refund_ai_call(db, D)
    assert db.query(AIUsage).one().calls == 1
    usage.refund_ai_call(db, D)
    usage.refund_ai_call(db, D)
    assert db.query(AIUsage).one().calls == 0


def test_quick_add_prompt_lists_categories():
    fake = FakeLLMClient(
        json_replies=[
            {"name": "Run", "type": "duration", "target_minutes": 30, "category_name": "Health"}
        ]
    )
    draft = quick_add(fake, "run daily", ["Health", "Work"])
    assert draft.category_name == "Health" and "Work" in fake.calls[0][1]


def test_plan_requires_3_to_6():
    d = {"name": "a", "type": "check"}
    with pytest.raises(AppError) as e:
        plan_for_goal(FakeLLMClient(json_replies=[{"drafts": [d] * 7}]), "goal")
    assert e.value.code == "ai_unparseable"
    assert len(plan_for_goal(FakeLLMClient(json_replies=[{"drafts": [d] * 4}]), "goal")) == 4


def test_every_feature_leaves_room_for_thinking(db):
    # Adaptive thinking tokens count toward max_tokens, so each feature asks for 4000.
    fake = FakeLLMClient(
        json_replies=[
            {"name": "Run", "type": "check"},
            {"drafts": [{"name": "a", "type": "check"}] * 3},
        ],
        text_replies=[REVIEW],
    )
    quick_add(fake, "run", [])
    plan_for_goal(fake, "goal")
    generate_review(db, fake, date(2026, 12, 7), get_app_settings(db), "m")
    assert fake.max_tokens == [4000, 4000, 4000]


def test_unparseable_reply_is_billable():
    with pytest.raises(AppError) as e:
        quick_add(FakeLLMClient(json_replies=[{"name": "x", "type": "count"}]), "x", [])
    assert e.value.code == "ai_unparseable" and e.value.billable is True
