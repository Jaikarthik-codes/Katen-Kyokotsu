from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


class BadRequest(AppError):
    def __init__(self, code: str = "bad_request", message: str = "", details: Any = None):
        super().__init__(400, code, message, details)


class Unauthorized(AppError):
    def __init__(self, code: str = "locked", message: str = "", details: Any = None):
        super().__init__(401, code, message, details)


class Forbidden(AppError):
    def __init__(self, code: str = "forbidden", message: str = "", details: Any = None):
        super().__init__(403, code, message, details)


class NotFound(AppError):
    def __init__(self, code: str = "not_found", message: str = "", details: Any = None):
        super().__init__(404, code, message, details)


class Conflict(AppError):
    def __init__(self, code: str = "conflict", message: str = "", details: Any = None):
        super().__init__(409, code, message, details)


class RateLimited(AppError):
    def __init__(self, code: str = "rate_limited", message: str = "", details: Any = None):
        super().__init__(429, code, message, details)


class ServiceUnavailable(AppError):
    def __init__(self, code: str = "unavailable", message: str = "", details: Any = None):
        super().__init__(503, code, message, details)


def error_response(status: int, code: str, message: str, details: Any = None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "details": details}},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(
            422, "validation_error", "Invalid input", jsonable_encoder(exc.errors())
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return error_response(exc.status_code, code, str(exc.detail))
