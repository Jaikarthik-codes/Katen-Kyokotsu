import logging
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.main as main_module
from app.core.errors import register_error_handlers
from app.spa import register_spa


@pytest.fixture
def public_dir(tmp_path: Path) -> Path:
    public = tmp_path / "public"
    (public / "assets").mkdir(parents=True)
    (public / "index.html").write_text("<html>APP</html>")
    (public / "sw.js").write_text("console.log('sw')")
    (public / "assets" / "app-123.js").write_text("export const a = 1")
    # A secret next to (outside) public_dir that must never be served.
    (tmp_path / "secret.txt").write_text("SECRET")
    return public


def make_client(public: Path) -> TestClient:
    app = FastAPI()
    register_error_handlers(app)
    register_spa(app, public)
    return TestClient(app)


def test_spa_serves_index_for_deep_link(public_dir):
    r = make_client(public_dir).get("/stats")
    assert r.status_code == 200 and "APP" in r.text
    assert r.headers["content-type"].startswith("text/html")


def test_spa_serves_index_for_nested_deep_link_and_root(public_dir):
    client = make_client(public_dir)
    assert "APP" in client.get("/routines/abc").text
    assert "APP" in client.get("/").text


def test_deep_link_is_not_cached(public_dir):
    r = make_client(public_dir).get("/stats")
    assert r.headers["cache-control"] == "no-cache"


def test_deep_link_head_request(public_dir):
    r = make_client(public_dir).head("/stats")
    assert r.status_code == 200


def test_unknown_api_path_stays_json(public_dir):
    r = make_client(public_dir).get("/api/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_unknown_api_path_any_method_is_404_not_405(public_dir):
    client = make_client(public_dir)
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        r = client.request(method, "/api/nope")
        assert r.status_code == 404, method
        assert r.json()["error"]["code"] == "not_found"
    assert client.get("/api").json()["error"]["code"] == "not_found"


def test_non_api_write_method_is_rejected_as_json(public_dir):
    r = make_client(public_dir).post("/stats")
    assert r.status_code == 405
    assert r.json()["error"]["code"] == "method_not_allowed"


def test_no_public_dir_no_fallback(tmp_path):
    r = make_client(tmp_path / "missing").get("/stats")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_existing_file_is_served_as_the_file(public_dir):
    client = make_client(public_dir)
    r = client.get("/sw.js")
    assert r.status_code == 200 and r.text == "console.log('sw')"
    assert "javascript" in r.headers["content-type"]
    r = client.get("/assets/app-123.js")
    assert r.status_code == 200 and r.text == "export const a = 1"


def test_existing_file_head_request(public_dir):
    assert make_client(public_dir).head("/sw.js").status_code == 200


def test_web_app_files_get_their_media_type_even_if_the_platform_lacks_it(public_dir, monkeypatch):
    # The function serves the built site on Vercel, so the manifest and the service worker must
    # not depend on the runtime's mimetypes table (a service worker with a non-JS type is
    # rejected by the browser).
    monkeypatch.setattr("starlette.responses.guess_type", lambda *a, **k: (None, None))
    (public_dir / "manifest.webmanifest").write_text('{"name": "Routine Tracker"}')
    client = make_client(public_dir)
    assert (
        client.get("/manifest.webmanifest")
        .headers["content-type"]
        .startswith("application/manifest+json")
    )
    assert client.get("/sw.js").headers["content-type"].startswith("text/javascript")
    assert client.get("/assets/app-123.js").headers["content-type"].startswith("text/javascript")


def test_missing_asset_is_json_404_never_html(public_dir):
    r = make_client(public_dir).get("/assets/x.js")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_directory_path_falls_back_to_index(public_dir):
    assert "APP" in make_client(public_dir).get("/assets").text


@pytest.mark.parametrize(
    "path",
    [
        "/../secret.txt",
        "/..%2fsecret.txt",
        "/..%2f..%2fpyproject.toml",
        "/%2e%2e/secret.txt",
        "/assets/..%2f..%2fsecret.txt",
        "/%2fetc%2fpasswd",
        "/a%00b.txt",
    ],
)
def test_path_traversal_never_serves_outside_public(public_dir, path):
    r = make_client(public_dir).get(path)
    assert "SECRET" not in r.text
    assert "routine-tracker" not in r.text
    assert "root:" not in r.text


def test_create_app_registers_spa_last(tmp_path, monkeypatch):
    public = tmp_path / "public"
    public.mkdir()
    (public / "index.html").write_text("<html>APP</html>")
    monkeypatch.setattr(main_module, "PUBLIC_DIR", public)
    client = TestClient(main_module.create_app())
    assert client.get("/api/health").json() == {"status": "ok"}
    assert "APP" in client.get("/stats").text
    assert client.get("/api/nope").json()["error"]["code"] == "not_found"


def test_public_dir_is_repo_root_public():
    repo_root = Path(main_module.__file__).resolve().parent.parent
    assert (repo_root / "public") == main_module.PUBLIC_DIR


def test_post_to_real_api_route_is_405_with_fallback_active(public_dir):
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/things")
    def things():
        return []

    register_spa(app, public_dir)
    client = TestClient(app)
    r = client.post("/api/health")
    assert r.status_code == 405 and r.json()["error"]["code"] == "method_not_allowed"
    r = client.get("/api/things/", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"].endswith("/api/things")
    assert client.request("TRACE", "/api/nope").status_code == 404


def test_warns_on_vercel_when_index_is_missing(tmp_path, monkeypatch, caplog):
    monkeypatch.setenv("VERCEL", "1")
    with caplog.at_level(logging.WARNING, logger="app.spa"):
        make_client(tmp_path / "missing")
    assert "index.html" in caplog.text


def test_no_warning_off_vercel_when_index_is_missing(tmp_path, monkeypatch, caplog):
    monkeypatch.delenv("VERCEL", raising=False)
    with caplog.at_level(logging.WARNING, logger="app.spa"):
        make_client(tmp_path / "missing")
    assert caplog.text == ""
