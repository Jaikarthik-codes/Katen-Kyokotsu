from fastapi import FastAPI

from app.core.errors import register_error_handlers
from app.routers import api_router


def create_app() -> FastAPI:
    app = FastAPI(title="Routine Tracker", docs_url=None, redoc_url=None, openapi_url=None)
    register_error_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
