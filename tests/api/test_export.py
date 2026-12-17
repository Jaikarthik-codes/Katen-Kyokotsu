from datetime import date

from app.models import RoutineType
from app.services.export import csv_safe
from tests.factories import make_category, make_entry, make_routine


def test_export_json_has_no_secrets(unlocked_client):
    text = unlocked_client.get("/api/export.json").text
    assert "pin_hash" not in text and "token_hash" not in text
    assert "failed_unlocks" not in text and "locked_until" not in text


def test_export_json_contents(unlocked_client, db):
    cat = make_category(db, name="Reading")
    r = make_routine(db, name="Read", category_id=cat.id)
    make_entry(db, r, date(2026, 12, 14), done=True)
    unlocked_client.put("/api/journal/2026-12-14", json={"mood": 4})
    body = unlocked_client.get("/api/export.json").json()
    assert set(body) == {
        "exported_at",
        "settings",
        "categories",
        "routines",
        "entries",
        "journal",
        "badges",
    }
    assert "Reading" in [c["name"] for c in body["categories"]]
    assert body["routines"][0]["name"] == "Read"
    assert body["entries"][0]["date"] == "2026-12-14" and body["entries"][0]["done"] is True
    assert body["journal"][0]["mood"] == 4
    assert body["settings"]["timezone"] == "Asia/Kolkata"


def test_export_requires_device(client):
    assert client.get("/api/export.json").status_code == 401
    assert client.get("/api/export/entries.csv").status_code == 401


def test_entries_csv(unlocked_client, db):
    r = make_routine(db, name="=cmd")
    make_entry(db, r, date(2026, 12, 14), done=True, note="ok")
    res = unlocked_client.get("/api/export/entries.csv")
    assert res.headers["content-type"].startswith("text/csv")
    assert res.headers["content-disposition"] == 'attachment; filename="routine-entries.csv"'
    lines = res.text.strip().splitlines()
    assert lines[0] == "date,routine,type,done,value,logged_time,skipped,skip_reason,note"
    assert lines[1].startswith("2026-12-14,'=cmd,check,true")
    assert lines[1].endswith(",ok")


def test_entries_csv_sorted_and_quoted(unlocked_client, db):
    a = make_routine(db, name="B", type=RoutineType.check)
    b = make_routine(db, name="A", type=RoutineType.check)
    make_entry(db, a, date(2026, 12, 13), note="x, y")
    make_entry(db, a, date(2026, 12, 14))
    make_entry(db, b, date(2026, 12, 14), skipped=True)
    lines = unlocked_client.get("/api/export/entries.csv").text.strip().splitlines()
    assert [ln.split(",")[:2] for ln in lines[1:]] == [
        ["2026-12-13", "B"],
        ["2026-12-14", "A"],
        ["2026-12-14", "B"],
    ]
    assert lines[1].endswith('"x, y"')
    assert ",true," in lines[2] and ",false," in lines[3]


def test_csv_safe():
    for ch in "=+-@":
        assert csv_safe(f"{ch}x") == f"'{ch}x"
    assert csv_safe("plain") == "plain" and csv_safe("") == ""


def test_csv_safe_neutralises_leading_tab_and_carriage_return():
    assert csv_safe("\tx") == "'\tx"
    assert csv_safe("\rx") == "'\rx"
