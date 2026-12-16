from datetime import date

from app.models import AIReview, AIUsage
from app.services.ai import client as ai_client
from app.services.ai.client import get_llm_client
from tests.fakes import FakeLLMClient

COUNT_DRAFT = {
    "name": "Drink water",
    "type": "count",
    "target_count": 8,
    "unit": "glasses",
    "time_of_day": "morning",
    "schedule_type": "daily",
}
REVIEW_TEXT = "Went well: a\nSlipped: b\nOne suggestion: c"


def test_quick_add_returns_validated_draft(unlocked_client, app_overrides):
    fake = FakeLLMClient(json_replies=[COUNT_DRAFT])
    app_overrides(get_llm_client, fake)
    r = unlocked_client.post(
        "/api/ai/quick-add", json={"text": "drink 8 glasses of water every morning"}
    )
    assert r.status_code == 200 and r.json()["target_count"] == 8


def test_invalid_model_reply_is_422(unlocked_client, app_overrides):
    app_overrides(get_llm_client, FakeLLMClient(json_replies=[{"name": "x", "type": "count"}]))
    r = unlocked_client.post("/api/ai/quick-add", json={"text": "something"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "ai_unparseable"


def test_daily_cap(unlocked_client, app_overrides, db):
    db.add(AIUsage(local_date=date(2026, 12, 14), calls=30))
    db.flush()
    app_overrides(get_llm_client, FakeLLMClient(json_replies=[{}]))
    r = unlocked_client.post("/api/ai/quick-add", json={"text": "x"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "ai_daily_limit"


def test_each_call_consumes_one(unlocked_client, app_overrides, db):
    app_overrides(get_llm_client, FakeLLMClient(json_replies=[COUNT_DRAFT]))
    unlocked_client.post("/api/ai/quick-add", json={"text": "x"})
    usage = db.query(AIUsage).one()
    assert usage.calls == 1 and usage.local_date == date(2026, 12, 14)


def test_no_key_means_ai_unavailable(unlocked_client, monkeypatch):
    monkeypatch.delenv("VERCEL_OIDC_TOKEN", raising=False)
    r = unlocked_client.post("/api/ai/plan", json={"goal": "get fit"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "ai_unavailable"
    assert r.json()["error"]["message"] == "AI is not configured"


def test_plan_returns_drafts(unlocked_client, app_overrides):
    drafts = [{**COUNT_DRAFT, "name": f"R{i}", "why": "because"} for i in range(3)]
    app_overrides(get_llm_client, FakeLLMClient(json_replies=[{"drafts": drafts}]))
    r = unlocked_client.post("/api/ai/plan", json={"goal": "get fit"})
    assert r.status_code == 200 and len(r.json()["drafts"]) == 3


def test_plan_with_too_few_drafts_is_422(unlocked_client, app_overrides):
    app_overrides(get_llm_client, FakeLLMClient(json_replies=[{"drafts": [COUNT_DRAFT]}]))
    r = unlocked_client.post("/api/ai/plan", json={"goal": "get fit"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "ai_unparseable"


def test_text_length_validated(unlocked_client, app_overrides):
    app_overrides(get_llm_client, FakeLLMClient())
    assert unlocked_client.post("/api/ai/quick-add", json={"text": ""}).status_code == 422
    assert unlocked_client.post("/api/ai/plan", json={"goal": "x" * 301}).status_code == 422


def test_generate_and_list_reviews(unlocked_client, app_overrides):
    app_overrides(get_llm_client, FakeLLMClient(text_replies=[REVIEW_TEXT, REVIEW_TEXT]))
    r = unlocked_client.post("/api/ai/reviews/generate", json={})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"id", "period_start", "period_end", "content", "model", "created_at"}
    assert body["period_start"] == "2026-12-07" and body["period_end"] == "2026-12-13"
    # regenerating the same week upserts
    r2 = unlocked_client.post("/api/ai/reviews/generate", json={"period_start": "2026-12-07"})
    assert r2.json()["id"] == body["id"]
    listed = unlocked_client.get("/api/ai/reviews").json()
    assert [x["id"] for x in listed] == [body["id"]]


def test_reviews_newest_first(unlocked_client, db):
    for start in (date(2026, 11, 23), date(2026, 12, 7), date(2026, 11, 30)):
        db.add(
            AIReview(
                period_start=start,
                period_end=date.fromordinal(start.toordinal() + 6),
                content="c",
                model="m",
                stats={},
            )
        )
    db.flush()
    starts = [x["period_start"] for x in unlocked_client.get("/api/ai/reviews").json()]
    assert starts == ["2026-12-07", "2026-11-30", "2026-11-23"]


def test_incomplete_week_rejected(unlocked_client, app_overrides):
    app_overrides(get_llm_client, FakeLLMClient(text_replies=[REVIEW_TEXT]))
    r = unlocked_client.post("/api/ai/reviews/generate", json={"period_start": "2026-12-14"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_date"


def test_ai_requires_unlock(client):
    assert client.post("/api/ai/quick-add", json={"text": "x"}).status_code == 401


class _FailingLLM:
    def __init__(self, *, billable: bool) -> None:
        self.billable = billable

    def _fail(self, **kw):
        raise ai_client.AIUnavailable(billable=self.billable)

    generate_json = generate_text = _fail


def _calls_after_request(db) -> int:
    db.rollback()  # what the request's own session does with uncommitted work
    usage = db.query(AIUsage).one_or_none()
    return 0 if usage is None else usage.calls


def test_billable_ai_failure_keeps_the_daily_call(unlocked_client, app_overrides, db):
    app_overrides(get_llm_client, _FailingLLM(billable=True))
    r = unlocked_client.post("/api/ai/quick-add", json={"text": "x"})
    assert r.status_code == 503
    assert r.json()["error"] == {
        "code": "ai_unavailable",
        "message": "AI is temporarily unavailable. Try again later.",
        "details": None,
    }
    assert _calls_after_request(db) == 1


def test_unbillable_ai_failure_refunds_the_daily_call(unlocked_client, app_overrides, db):
    app_overrides(get_llm_client, _FailingLLM(billable=False))
    r = unlocked_client.post("/api/ai/plan", json={"goal": "get fit"})
    assert r.status_code == 503 and "billable" not in r.text
    assert _calls_after_request(db) == 0


def test_unparseable_reply_keeps_the_daily_call(unlocked_client, app_overrides, db):
    app_overrides(get_llm_client, FakeLLMClient(json_replies=[{"name": "x", "type": "count"}]))
    assert unlocked_client.post("/api/ai/quick-add", json={"text": "x"}).status_code == 422
    assert _calls_after_request(db) == 1


def test_billable_review_failure_keeps_the_daily_call(unlocked_client, app_overrides, db):
    app_overrides(get_llm_client, _FailingLLM(billable=True))
    assert unlocked_client.post("/api/ai/reviews/generate", json={}).status_code == 503
    assert _calls_after_request(db) == 1
