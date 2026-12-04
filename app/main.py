"""Main FastAPI application entry point with APScheduler lifecycle."""
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.api_router import api_router
from app.core.config import settings
from app.core.exceptions import InstaFlowException
from app.core.logging import logger
from app.database.session import init_db
from app.services.scheduler_service import scheduler_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle handler: initialize SQLite schema, crash-recover, and start APScheduler."""
    logger.info(f"Starting {settings.APP_NAME} in {settings.APP_ENV} mode...")
    init_db()
    scheduler_service.startup()
    logger.info("Database schemas and APScheduler initialized successfully")
    yield
    scheduler_service.shutdown()
    logger.info(f"Shutting down {settings.APP_NAME}...")


app = FastAPI(
    title=settings.APP_NAME,
    description="Open-source, self-hosted multi-account Instagram Reel bulk publisher.",
    version="0.2.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url=None,
)

# CORS middleware for local frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(InstaFlowException)
async def instaflow_exception_handler(request: Request, exc: InstaFlowException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.message, "status_code": exc.status_code},
    )


# Include API Router
app.include_router(api_router)


@app.get("/api/health", tags=["Health"])
def health_check():
    """Application health and status check."""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": "connected",
        "r2_configured": settings.is_r2_configured,
        "scheduler_running": scheduler_service.scheduler.running,
    }


# Serve static built frontend if dist directory exists
frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if frontend_dist.exists() and (frontend_dist / "index.html").exists():
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        file_path = (frontend_dist / full_path).resolve()
        if full_path and file_path.is_file() and frontend_dist.resolve() in file_path.parents:
            return FileResponse(file_path)
        return FileResponse(frontend_dist / "index.html")
