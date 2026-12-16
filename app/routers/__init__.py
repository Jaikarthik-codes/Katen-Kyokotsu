from fastapi import APIRouter

from app.routers import (
    ai,
    auth,
    categories,
    entries,
    export,
    gamification,
    health,
    internal,
    journal,
    push,
    routines,
    settings,
    stats,
    today,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(settings.router)
api_router.include_router(categories.router)
api_router.include_router(routines.router)
api_router.include_router(entries.router)
api_router.include_router(today.router)
api_router.include_router(stats.router)
api_router.include_router(journal.router)
api_router.include_router(gamification.router)
api_router.include_router(export.router)
api_router.include_router(push.router)
api_router.include_router(ai.router)
api_router.include_router(internal.router)
