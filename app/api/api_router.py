"""Central API router aggregating all route modules."""
from fastapi import APIRouter
from app.api.routes import (
    accounts,
    dashboard,
    history,
    imports,
    queue,
    settings,
    storage,
    videos,
)

api_router = APIRouter(prefix="/api")

api_router.include_router(dashboard.router)
api_router.include_router(settings.router)
api_router.include_router(queue.router)
api_router.include_router(videos.router)
api_router.include_router(imports.router)
api_router.include_router(history.router)
api_router.include_router(accounts.router)
api_router.include_router(storage.router)
