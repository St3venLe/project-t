"""Project T backend — FastAPI application entry point.

Start with: uvicorn app.backend.app.main:app --reload --port 8100
"""
from __future__ import annotations

import logging
import traceback
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.api import auth, calendar, dashboard, inbox, composer, posts, shorts, media, platforms, settings_api, templates
from app.services.scheduler import Scheduler

# ---- Logging configuration ----
_log_level = logging.DEBUG if settings.debug else logging.INFO
logging.basicConfig(
    level=_log_level,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
_log = logging.getLogger("project-t")

# Suppress noisy uvicorn access logs in dev
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

_log.info("Starting Project T backend — log level %s", logging.getLevelName(_log.level))

# Background scheduler
_scheduler = Scheduler(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle."""
    _scheduler.start()
    yield
    _scheduler.stop()


app = FastAPI(
    title="Project T",
    version="0.1.0",
    description="AI-first social media management platform",
    lifespan=lifespan,
)

# CORS — allow frontend dev server origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# GZip compression for all responses
app.add_middleware(GZipMiddleware, minimum_size=1000)

# API routes
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(inbox.router)
app.include_router(calendar.router)
app.include_router(composer.router)
app.include_router(posts.router)
app.include_router(shorts.router)
app.include_router(media.router)
app.include_router(platforms.router)
app.include_router(settings_api.router)
app.include_router(templates.router)

# Health check (before static mount so it takes priority)
@app.get("/api/health")
def health():
    _log.debug("Health check")
    return {"status": "ok", "app": "Project T", "version": "0.1.0"}


# Serve favicon.ico as favicon.svg to prevent 500 errors from browser requests
@app.get("/favicon.ico")
async def favicon():
    svg_path = settings.frontend_dir / "favicon.svg"
    if svg_path.exists():
        return FileResponse(str(svg_path), media_type="image/svg+xml")
    return RedirectResponse(url="favicon.svg")


# ---- Exception handlers ----


@app.exception_handler(404)
async def not_found_handler(request: Request, exc: Exception) -> JSONResponse:
    path = request.url.path
    # Only handle /api/* paths — let static file serving handle frontend routes
    if path.startswith("/api/"):
        _log.warning("404 — path not found: %s", path)
        return JSONResponse(
            status_code=404,
            content={"error": True, "message": f"Route not found: {path}", "code": "NOT_FOUND"},
        )
    # Return plain 404 for non-API paths (prevents re-raise → 500 chain)
    return JSONResponse(
        status_code=404,
        content={"error": True, "message": f"Not found: {path}", "code": "NOT_FOUND"},
    )


@app.exception_handler(500)
async def server_error_handler(request: Request, exc: Exception) -> JSONResponse:
    _log.error("500 — Internal server error on %s %s", request.method, request.url.path)
    _log.error("Traceback:\n%s", traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "message": "Internal server error. Please try again later.",
            "code": "INTERNAL_ERROR",
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    _log.error("Unhandled exception on %s %s: %s", request.method, request.url.path, exc)
    _log.error("Traceback:\n%s", traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "message": "An unexpected error occurred.",
            "code": "UNEXPECTED_ERROR",
        },
    )


# Cache-control headers middleware (applied before static file serving)
@app.middleware("http")
async def cache_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    # Cache static assets (CSS, JS, SVG) for 1 week
    path = request.url.path
    if any(path.endswith(ext) for ext in (".css", ".js", ".svg", ".png", ".jpg", ".woff2", ".ico")):
        response.headers["Cache-Control"] = "public, max-age=604800, immutable"
    # Short cache for API endpoints returning dashboard-like data
    elif path.startswith("/api/dashboard/") or path.startswith("/api/settings"):
        response.headers["Cache-Control"] = "private, max-age=10"
    return response


# Static files — serve the frontend
frontend_dir = settings.frontend_dir
if frontend_dir.exists():
    # Serve media uploads
    media_dir = settings.media_dir
    media_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/media", StaticFiles(directory=str(media_dir)), name="media")

    # Serve frontend
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")


# Run with: uvicorn app.backend.app.main:app --reload --port 8100
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.backend.app.main:app", host=settings.host, port=settings.port, reload=True)
