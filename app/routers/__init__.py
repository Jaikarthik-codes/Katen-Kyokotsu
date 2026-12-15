from fastapi import APIRouter

from app.routers import auth, categories, health, settings

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(settings.router)
api_router.include_router(categories.router)
