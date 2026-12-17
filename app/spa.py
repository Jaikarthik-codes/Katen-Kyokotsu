from pathlib import Path, PurePosixPath

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import NotFound

_READ_METHODS = ("GET", "HEAD")
_ALL_METHODS = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]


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
        return

    @app.api_route("/{path:path}", methods=_ALL_METHODS, include_in_schema=False)
    def fallback(path: str, request: Request) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise NotFound(message="Not Found")
        if request.method not in _READ_METHODS:
            raise StarletteHTTPException(405, "Method Not Allowed")
        found = _existing_file(public_dir, path)
        if found is not None:
            return FileResponse(found)
        if PurePosixPath(path).suffix:
            raise NotFound(message="Not Found")
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
