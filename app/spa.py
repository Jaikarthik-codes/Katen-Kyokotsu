import logging
import os
from pathlib import Path, PurePosixPath

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.routing import APIRoute
from starlette.routing import Match

from app.core.errors import NotFound

logger = logging.getLogger(__name__)


class _NonApiRoute(APIRoute):
    """Never matches /api or /api/...: Starlette then answers API paths (404/405/307) exactly
    as it does without the fallback."""

    def matches(self, scope):
        path = scope.get("path", "")
        if path == "/api" or path.startswith("/api/"):
            return Match.NONE, {}
        return super().matches(scope)


def _existing_file(public_dir: Path, path: str) -> Path | None:
    """The file `path` names inside public_dir, or None (also for anything escaping it)."""
    try:
        candidate = (public_dir / path).resolve()
        if candidate.is_relative_to(public_dir.resolve()) and candidate.is_file():
            return candidate
    except (ValueError, OSError):
        pass
    return None


def register_spa(app: FastAPI, public_dir: Path) -> None:
    """Serve the built website for everything the API does not handle (register this last).

    On Vercel the CDN serves public/ files before the function runs; this catch-all covers deep
    links (/stats) and local prod-like runs. It is a no-op until public/index.html exists.
    """
    index = public_dir / "index.html"
    if not index.is_file():
        if os.environ.get("VERCEL"):
            logger.warning(
                "SPA fallback disabled: %s is missing from the function bundle "
                "(vercel.json functions.includeFiles must contain public/index.html)",
                index,
            )
        return

    def fallback(path: str) -> FileResponse:
        found = _existing_file(public_dir, path)
        if found is not None:
            return FileResponse(found)
        if PurePosixPath(path).suffix:
            raise NotFound(message="Not Found")
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    app.router.routes.append(
        _NonApiRoute("/{path:path}", fallback, methods=["GET", "HEAD"], include_in_schema=False)
    )
