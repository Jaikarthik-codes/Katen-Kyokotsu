import importlib.util
import json
import re
import sys
from fnmatch import fnmatch
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def load_build_module():
    spec = importlib.util.spec_from_file_location("vercel_build", ROOT / "scripts/vercel_build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def build(monkeypatch):
    """The build script with subprocess and the copy step stubbed; `calls` records commands."""
    module = load_build_module()
    module.calls = []
    module.copied = []
    monkeypatch.setattr(module.subprocess, "run", lambda cmd, **kw: module.calls.append((cmd, kw)))
    monkeypatch.setattr(module, "copy_dist", lambda: module.copied.append(True))
    for name in ("DATABASE_URL", "VERCEL_ENV"):
        monkeypatch.delenv(name, raising=False)
    return module


def alembic_calls(build):
    return [cmd for cmd, _ in build.calls if "alembic" in cmd]


def test_build_skips_migrations_without_db(build, capsys):
    assert build.main() == 0
    assert "Skipping migrations: DATABASE_URL not set" in capsys.readouterr().out
    assert alembic_calls(build) == []
    assert build.copied == [True]
    assert [cmd for cmd, _ in build.calls] == [["npm", "ci"], ["npm", "run", "build"]]
    assert all(kw["check"] is True and kw["cwd"] == ROOT / "frontend" for _, kw in build.calls)


def test_build_skips_migrations_on_preview(build, monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql://x")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    assert build.main() == 0
    assert "Skipping migrations: preview build" in capsys.readouterr().out
    assert alembic_calls(build) == []


def test_build_skips_migrations_on_development(build, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://x")
    monkeypatch.setenv("VERCEL_ENV", "development")
    assert build.main() == 0
    assert alembic_calls(build) == []


@pytest.mark.parametrize("vercel_env", ["production", None])
def test_build_migrates_on_production_or_local(build, monkeypatch, vercel_env):
    monkeypatch.setenv("DATABASE_URL", "postgresql://x")
    if vercel_env:
        monkeypatch.setenv("VERCEL_ENV", vercel_env)
    assert build.main() == 0
    assert alembic_calls(build) == [[sys.executable, "-m", "alembic", "upgrade", "head"]]
    migrate_kw = build.calls[-1][1]
    assert migrate_kw["check"] is True and migrate_kw["cwd"] == ROOT


def test_build_fails_clearly_when_a_step_fails(build, monkeypatch, capsys):
    def boom(cmd, **kw):
        raise build.subprocess.CalledProcessError(2, cmd)

    monkeypatch.setattr(build.subprocess, "run", boom)
    assert build.main() == 1
    assert "Build failed" in capsys.readouterr().err
    assert build.copied == []


def test_build_fails_when_npm_is_missing(build, monkeypatch, capsys):
    def missing(cmd, **kw):
        raise FileNotFoundError(cmd[0])

    monkeypatch.setattr(build.subprocess, "run", missing)
    assert build.main() == 1
    assert "Build failed" in capsys.readouterr().err


def test_copy_dist_replaces_public_with_a_fresh_copy(monkeypatch, tmp_path):
    module = load_build_module()
    dist = tmp_path / "frontend" / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("NEW")
    (dist / "assets" / "a.js").write_text("js")
    public = tmp_path / "public"
    public.mkdir()
    (public / "stale.txt").write_text("old")
    monkeypatch.setattr(module, "DIST_DIR", dist)
    monkeypatch.setattr(module, "PUBLIC_DIR", public)
    module.copy_dist()
    assert sorted(p.name for p in public.iterdir()) == ["assets", "index.html"]
    assert (public / "index.html").read_text() == "NEW"
    assert (public / "assets" / "a.js").read_text() == "js"


def test_copy_dist_fails_without_a_build(monkeypatch, tmp_path):
    module = load_build_module()
    monkeypatch.setattr(module, "DIST_DIR", tmp_path / "nope")
    monkeypatch.setattr(module, "PUBLIC_DIR", tmp_path / "public")
    with pytest.raises(FileNotFoundError):
        module.copy_dist()


def test_pyproject_declares_the_vercel_build_command():
    text = (ROOT / "pyproject.toml").read_text()
    assert re.search(
        r'\[tool\.vercel\.scripts\]\s*\nbuild = "python scripts/vercel_build\.py"', text
    )


def expand_braces(pattern: str) -> list[str]:
    m = re.search(r"\{([^{}]*)\}", pattern)
    if not m:
        return [pattern]
    return [
        expanded
        for option in m.group(1).split(",")
        for expanded in expand_braces(pattern[: m.start()] + option + pattern[m.end() :])
    ]


def excluded(pattern: str, path: str) -> bool:
    # fnmatch's "*" also crosses "/", which is how the glob "dir/**" behaves for our purposes.
    return any(fnmatch(path, p.replace("**", "*")) for p in expand_braces(pattern))


def test_vercel_json_schedule_and_function_config():
    config = json.loads((ROOT / "vercel.json").read_text())
    tick = config["schedules"]["tick"]
    assert tick == {
        "schedule": "*/15 * * * *",
        "path": "/api/internal/tick",
        "requestMethod": "GET",
    }
    assert list(config["functions"]) == ["app/main.py"]
    assert (ROOT / "app/main.py").is_file()
    function = config["functions"]["app/main.py"]
    # The Python builder always excludes "**/public/**" from the function bundle (excludeFiles
    # cannot undo that), and the CDN does not pick up a public/ that the build script creates
    # (verified on a real deployment: /assets/*, /sw.js and /manifest.webmanifest all reached
    # the function). So the whole built site goes back into the bundle and the SPA fallback
    # serves it.
    assert function["includeFiles"] == "public/**"
    for served in (
        "public/index.html",
        "public/assets/index-abc123.js",
        "public/sw.js",
        "public/manifest.webmanifest",
    ):
        assert excluded(function["includeFiles"], served), served
    for kept in ("public/index.html", "app/main.py", "alembic/env.py", "alembic.ini"):
        assert not excluded(function["excludeFiles"], kept), kept
    for dropped in (
        "frontend/src/main.tsx",
        "tests/test_spa.py",
        "docs/x.md",
        ".github/workflows/ci.yml",
    ):
        assert excluded(function["excludeFiles"], dropped), dropped


def test_vercel_json_caches_service_worker_never_and_assets_forever():
    headers = {
        h["source"]: h["headers"][0]
        for h in json.loads((ROOT / "vercel.json").read_text())["headers"]
    }
    assert headers["/sw.js"] == {"key": "Cache-Control", "value": "no-cache"}
    assert "immutable" in headers["/assets/(.*)"]["value"]


def test_public_stays_git_ignored():
    assert "/public/" in (ROOT / ".gitignore").read_text().splitlines()
