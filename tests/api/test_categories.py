import uuid

from tests.factories import make_category, make_routine


def test_requires_device(client):
    assert client.get("/api/categories").status_code == 401


def test_category_crud_and_duplicate(unlocked_client):
    r = unlocked_client.post(
        "/api/categories", json={"name": "Fitness", "color": "#FF0000", "icon": "dumbbell"}
    )
    assert r.status_code == 201
    dup = unlocked_client.post(
        "/api/categories", json={"name": "fitness", "color": "#00FF00", "icon": "x"}
    )
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "duplicate_name"


def test_positions_and_ordering(unlocked_client):
    # first-time setup seeds default categories; new ones go after the last of them
    last = max(c["position"] for c in unlocked_client.get("/api/categories").json())
    a = unlocked_client.post(
        "/api/categories", json={"name": "  A  ", "color": "#000000", "icon": "a"}
    ).json()
    b = unlocked_client.post(
        "/api/categories", json={"name": "B", "color": "#000000", "icon": "b"}
    ).json()
    assert a["name"] == "A"
    assert (a["position"], b["position"]) == (last + 1, last + 2)
    assert [c["name"] for c in unlocked_client.get("/api/categories").json()][-2:] == ["A", "B"]


def test_patch_category(unlocked_client, db):
    make_category(db, name="Other", position=100)
    cat = make_category(db, name="Quokka", position=101)
    r = unlocked_client.patch(f"/api/categories/{cat.id}", json={"color": "#123456"})
    assert r.status_code == 200
    assert (r.json()["name"], r.json()["color"]) == ("Quokka", "#123456")
    # renaming to own name in a different case is fine
    assert (
        unlocked_client.patch(f"/api/categories/{cat.id}", json={"name": "QUOKKA"}).status_code
        == 200
    )
    clash = unlocked_client.patch(f"/api/categories/{cat.id}", json={"name": "other"})
    assert clash.status_code == 409 and clash.json()["error"]["code"] == "duplicate_name"


def test_category_validation(unlocked_client):
    for body in (
        {"name": "", "color": "#000000", "icon": "a"},
        {"name": "   ", "color": "#000000", "icon": "a"},
        {"name": "x", "color": "red", "icon": "a"},
        {"name": "x", "color": "#000000", "icon": ""},
        {"name": "x" * 41, "color": "#000000", "icon": "a"},
    ):
        assert unlocked_client.post("/api/categories", json=body).status_code == 422


def test_not_found(unlocked_client):
    missing = uuid.uuid4()
    r = unlocked_client.patch(f"/api/categories/{missing}", json={"name": "z"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert unlocked_client.delete(f"/api/categories/{missing}").status_code == 404


def test_deleting_category_keeps_routines(unlocked_client, db):
    cat = make_category(db, name="Temp")
    routine = make_routine(db, category_id=cat.id)
    assert unlocked_client.delete(f"/api/categories/{cat.id}").status_code == 204
    db.refresh(routine)
    assert routine.category_id is None
