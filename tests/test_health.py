def test_health_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_unknown_route_uses_error_shape(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_health_fails_visibly_when_settings_are_invalid(app):
    from fastapi.testclient import TestClient

    from app.core.config import get_settings

    def broken():
        raise ValueError("DATABASE_URL must be set in production")

    app.dependency_overrides[get_settings] = broken
    r = TestClient(app, raise_server_exceptions=False).get("/api/health")
    assert r.status_code == 500 and r.json()["error"]["code"] == "internal_error"
