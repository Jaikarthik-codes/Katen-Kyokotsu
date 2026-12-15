from fastapi import Depends, FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse

from app.core.errors import register_error_handlers
from app.deps import docs_guard
from app.routers import api_router


def create_app() -> FastAPI:
    app = FastAPI(title="Routine Tracker", docs_url=None, redoc_url=None, openapi_url=None)
    register_error_handlers(app)
    app.include_router(api_router)

    @app.get("/api/openapi.json", include_in_schema=False, dependencies=[Depends(docs_guard)])
    def openapi_json() -> JSONResponse:
        return JSONResponse(app.openapi())

    @app.get("/api/docs", include_in_schema=False, dependencies=[Depends(docs_guard)])
    def docs() -> HTMLResponse:
        return get_swagger_ui_html(openapi_url="/api/openapi.json", title="Routine Tracker")

    return app


app = create_app()
