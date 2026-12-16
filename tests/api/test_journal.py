import pytest


def test_journal_upsert_and_read(unlocked_client):
    body = {"mood": 4, "energy": 3, "sleep_hours": 7.5, "note": "Good day"}
    r = unlocked_client.put("/api/journal/2026-12-14", json=body)
    assert r.status_code == 200
    assert r.json() == {"date": "2026-12-14", **body, "new_badges": []}
    got = unlocked_client.get("/api/journal/2026-12-14").json()
    assert got["sleep_hours"] == 7.5
    assert got["mood"] == 4


def test_journal_put_twice_replaces(unlocked_client):
    unlocked_client.put("/api/journal/2026-12-14", json={"mood": 4, "note": "a"})
    r = unlocked_client.put("/api/journal/2026-12-14", json={"energy": 2})
    assert r.json() == {
        "date": "2026-12-14",
        "mood": None,
        "energy": 2,
        "sleep_hours": None,
        "note": None,
        "new_badges": [],
    }
    assert len(unlocked_client.get("/api/journal?from=2026-12-14&to=2026-12-14").json()) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"mood": 6},
        {"mood": 0},
        {"energy": 0},
        {"sleep_hours": 7.3},
        {"sleep_hours": 25},
        {"sleep_hours": -0.5},
        {"note": "x" * 2001},
    ],
)
def test_journal_validation(unlocked_client, body):
    assert unlocked_client.put("/api/journal/2026-12-14", json=body).status_code == 422


def test_journal_future_date(unlocked_client):
    r = unlocked_client.put("/api/journal/2026-12-15", json={"mood": 3})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_date"


def test_journal_get_missing(unlocked_client):
    assert unlocked_client.get("/api/journal/2026-12-10").status_code == 404


def test_journal_list_ordered_and_ranged(unlocked_client):
    for d in ["2026-12-12", "2026-12-10", "2026-12-14"]:
        unlocked_client.put(f"/api/journal/{d}", json={"mood": 3})
    r = unlocked_client.get("/api/journal?from=2026-12-10&to=2026-12-13")
    assert [e["date"] for e in r.json()] == ["2026-12-10", "2026-12-12"]


def test_journal_list_range_errors(unlocked_client):
    r = unlocked_client.get("/api/journal?from=2026-12-14&to=2026-12-10")
    assert (r.status_code, r.json()["error"]["code"]) == (400, "invalid_range")
    r = unlocked_client.get("/api/journal?from=2025-01-01&to=2026-12-14")
    assert (r.status_code, r.json()["error"]["code"]) == (400, "range_too_large")


def test_journal_requires_device(client):
    assert client.get("/api/journal?from=2026-12-10&to=2026-12-14").status_code == 401
