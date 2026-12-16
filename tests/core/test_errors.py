import logging

from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError


def _client_raising(app, path: str, exc: Exception) -> TestClient:
    @app.get(path)
    def _boom() -> None:
        raise exc

    return TestClient(app, raise_server_exceptions=False)


def test_unhandled_exception_returns_json_500(app, caplog):
    with (
        caplog.at_level(logging.ERROR, logger="app"),
        _client_raising(app, "/api/boom", RuntimeError("secret detail")) as client,
    ):
        r = client.get("/api/boom")
    assert r.status_code == 500
    assert r.headers["content-type"] == "application/json"
    assert r.json() == {
        "error": {
            "code": "internal_error",
            "message": "Something went wrong. Try again.",
            "details": None,
        }
    }
    assert "secret detail" not in r.text
    # The traceback is still logged for the operator.
    assert any(rec.exc_info and rec.exc_info[0] is RuntimeError for rec in caplog.records)


def test_integrity_error_returns_409_conflict(app):
    exc = IntegrityError("INSERT INTO x", {}, Exception("duplicate key value"))
    with _client_raising(app, "/api/dup", exc) as client:
        r = client.get("/api/dup")
    assert r.status_code == 409
    assert r.headers["content-type"] == "application/json"
    error = r.json()["error"]
    assert error["code"] == "conflict" and error["details"] is None
    assert error["message"] and "duplicate key" not in r.text
