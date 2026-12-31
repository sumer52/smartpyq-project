"""Smart PYQ FastAPI Application

A comprehensive platform for managing Previous Year Question papers
with AI-powered chatbot, multi-tenant support, and secure file management.
"""

import logging
from contextlib import asynccontextmanager


from fastapi import FastAPI, status, Depends
from starlette.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from .core.limiter import limiter
from .core.config import settings, validate_production_settings
from .core.staging_cors import with_staging_preview_origin
from .core.database import get_db, AsyncSession
from .core.database import engine, Base
from .core.db_connection import is_neon_url
from .core.logging import setup_logging
from .middleware.error_handler import ErrorHandlerMiddleware
from .middleware.security import SecurityHeadersMiddleware
from .middleware.request_id import RequestIDMiddleware
from .routers import (
    auth_router,
    papers_router,
    chat_router,
    features_router,
    admin_router
)
from .routers.bookmarks import router as bookmarks_router
from .routers.metrics import router as metrics_router
from .routers.analysis import router as analysis_router
from .routers.answers import router as answers_router
from .routers.intro_analytics import router as intro_analytics_router
from .routers.support import router as support_router
from .routers.search import router as search_router
from .routers.ai import router as ai_router

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

# Rate limiter
# (limiter lives in app.core.limiter so routers share the same instance)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events with graceful shutdown."""
    import asyncio
    import signal
    
    # Startup
    logger.info("Starting Smart PYQ application...")
    
    # Validate production settings (exits if critical issues found)
    validate_production_settings()
    
    # Database tables managed by Alembic migrations only.
    try:
        if engine is not None:
            async with engine.connect() as conn:
                import sqlalchemy as _sa
                result = await conn.execute(_sa.text("SELECT 1"))
                if result.scalar() == 1:
                    logger.info("Database connection verified")
        else:
            logger.warning("No database engine available")
    except Exception as e:
        logger.warning("Could not verify database connection: %s", type(e).__name__)

    index_task = None
    if settings.MIGRATION_MAINTENANCE_MODE:
        logger.info("Database migration maintenance enabled; seeding and indexing paused")
    else:
        # Seed demo content once per boot (idempotent).
        try:
            from app.utils.bootstrap import ensure_default_tenant
            await ensure_default_tenant()
            from app.scripts.seed_demo_papers import seed as _seed_papers
            await _seed_papers()
            logger.info("Demo paper seed checked")
        except Exception as e:
            logger.warning("Demo paper seed skipped: %s", type(e).__name__)

        from app.services.approved_index import approved_index_loop
        index_task = asyncio.create_task(approved_index_loop())
    logger.info("Smart PYQ application started successfully")

    try:
        yield
    finally:
        if index_task is not None:
            index_task.cancel()
            try:
                await index_task
            except asyncio.CancelledError:
                pass

    # Graceful shutdown
    logger.info("Initiating graceful shutdown...")
    
    # Set shutdown timeout
    shutdown_timeout = 30  # seconds
    
    try:
        # Dispose database connections
        if engine is not None:
            await asyncio.wait_for(engine.dispose(), timeout=10)
            logger.info("Database connections closed")
    except asyncio.TimeoutError:
        logger.warning("Database shutdown timed out")
    except Exception as e:
        logger.error(f"Error during database shutdown: {e}")
    
    logger.info("Smart PYQ application shutdown complete")


# Create FastAPI application
app = FastAPI(
    title="Smart PYQ API",
    description="A comprehensive platform for managing Previous Year Question papers with AI-powered features",
    version="1.0.0",
    docs_url="/docs" if settings.ENV == "development" else None,
    redoc_url="/redoc" if settings.ENV == "development" else None,
    lifespan=lifespan
)

# Add rate limiting middleware
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# Add request ID middleware (must be first to capture all requests)
app.add_middleware(RequestIDMiddleware)

# Add security middleware
app.add_middleware(SecurityHeadersMiddleware)

# Add error handling middleware
app.add_middleware(ErrorHandlerMiddleware)

class MigrationMaintenanceMiddleware:
    """Freeze all application traffic that could access or modify the database."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if settings.MIGRATION_MAINTENANCE_MODE:
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1013})
                return
            if scope["type"] == "http" and scope["path"] not in ("/health", "/ready"):
                response = JSONResponse(
                    {"detail": "SmartPYQ is temporarily undergoing database maintenance. Please try again shortly."},
                    status_code=503,
                    headers={"Retry-After": "120", "Cache-Control": "no-store"},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


app.add_middleware(MigrationMaintenanceMiddleware)

class StagingReadOnlyMiddleware:
    """Public sample-only staging cannot accept accounts, files or mutations."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if settings.ENV == "staging":
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
                return
            if scope["type"] == "http" and scope["method"] not in ("GET", "HEAD", "OPTIONS"):
                response = JSONResponse(
                    {"detail": "Sample-only staging is read-only. Account registration, uploads and analysis submissions are disabled."},
                    status_code=403,
                    headers={"Cache-Control": "no-store"},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


app.add_middleware(StagingReadOnlyMiddleware)

# Add CORS middleware
# Effective origins = ALLOWED_ORIGINS + CORS_ORIGINS + FRONTEND_URL (merged,
# deduplicated). All three are accepted as comma-separated strings or lists;
# this makes a missing/partial CORS_ORIGINS config non-fatal in production.
def _as_origin_list(value) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        return [o.strip().rstrip("/") for o in value.split(",") if o.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(o).strip().rstrip("/") for o in value if str(o).strip()]
    return []

cors_origins = []
for _src in (settings.ALLOWED_ORIGINS, settings.CORS_ORIGINS, settings.FRONTEND_URL):
    for _o in _as_origin_list(_src):
        if _o not in cors_origins:
            cors_origins.append(_o)

cors_origins = with_staging_preview_origin(cors_origins, settings.ENV, settings.STAGING_PREVIEW_ORIGIN)
logger.info(f"CORS allow-list: {cors_origins}")

# Vercel preview deployments get a unique subdomain per build (e.g.
# project-abc123-team.vercel.app); an exact-match list can never cover
# them. This scoped regex accepts *.vercel.app WITHOUT the overly broad
# "*". Trailing-slash mistakes in env vars are already stripped above.
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=None if settings.ENV == "staging" else r"https://[a-z0-9-]+\.vercel\.app",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    allow_headers=["*"],
)

# Add trusted host middleware
if settings.ALLOWED_HOSTS:
    # Normalize patterns: Starlette only matches "*", exact hosts, or
    # "*.domain" wildcards. A leading-dot form like ".onrender.com"
    # (as stored in env vars) silently matches NOTHING and 400s every
    # public request, so rewrite it to the wildcard form Starlette wants.
    normalized_hosts = [
        ("*" + host) if host.startswith(".") else host
        for host in settings.ALLOWED_HOSTS
    ]
    # In development and test environments, allow all hosts — the test
    # client (httpx ASGITransport / TestClient) sends no production Host,
    # and the allowlist would 400 every request, as CI's ENV=test run hit.
    trusted_hosts = ["*"] if settings.ENV in ("development", "test") else normalized_hosts

    class _HealthBypassTrustedHost(TrustedHostMiddleware):
        """Skip the host allowlist for health endpoints.

        Platform health probes (Render's internal load balancer) send
        their own Host header; rejecting them 400s the probe, fails the
        deploy's health gate, and rolls the release back.
        """

        async def __call__(self, scope, receive, send):
            if scope.get("type") == "http" and scope.get("path") in ("/health", "/ready"):
                await self.app(scope, receive, send)
                return
            await super().__call__(scope, receive, send)

    app.add_middleware(
        _HealthBypassTrustedHost,
        allowed_hosts=trusted_hosts
    )


# Include API routers
app.include_router(auth_router, prefix="/api/v1")
app.include_router(papers_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(features_router, prefix="/api/v1")
app.include_router(bookmarks_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(metrics_router, prefix="/api/v1")
app.include_router(answers_router, prefix="/api/v1")
app.include_router(analysis_router, prefix="/api/v1/analysis")
app.include_router(intro_analytics_router, prefix="/api/v1")
app.include_router(support_router, prefix="/api/v1")
app.include_router(search_router, prefix="/api/v1")
app.include_router(ai_router, prefix="/api/v1")

# Health check endpoint (liveness)
@app.get("/health")
async def health_check():
    """Health check endpoint - confirms process is alive."""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "environment": settings.ENV,
        "service": "smartpyq-api",
        "maintenance": settings.MIGRATION_MAINTENANCE_MODE
    }


# Readiness check endpoint
@app.get("/ready")
async def readiness_check():
    """Readiness check - confirms dependencies are reachable."""
    import time
    checks = {}
    overall_status = "ready"
    
    # Check database
    try:
        from app.core.database import engine
        if engine is not None:
            async with engine.connect() as conn:
                await conn.execute(__import__('sqlalchemy').text("SELECT 1"))
            checks["database"] = {
                "status": "healthy", "latency_ms": 0,
                "provider": "neon" if is_neon_url(engine.url) else engine.url.get_backend_name(),
            }
        else:
            checks["database"] = {"status": "unavailable"}
            overall_status = "not_ready"
    except Exception as e:
        # Readiness is a public probe: report the failure class, not the DSN or
        # driver internals.
        checks["database"] = {"status": "unhealthy", "error": type(e).__name__}
        overall_status = "not_ready"
    
    # Check Supabase Storage (optional)
    if settings.USE_SUPABASE_STORAGE and settings.SUPABASE_URL:
        try:
            from app.utils.supabase_client import get_supabase_admin
            client = get_supabase_admin()
            if client is not None:
                # Verify the bucket is actually reachable with the service key
                client.storage.from_(settings.SUPABASE_STORAGE_BUCKET).list(options={"limit": 1})
                checks["storage"] = {"status": "configured", "provider": "supabase", "bucket": settings.SUPABASE_STORAGE_BUCKET}
            else:
                checks["storage"] = {"status": "misconfigured", "reason": "service-role/secret key missing"}
        except Exception as e:
            checks["storage"] = {"status": "degraded", "error": type(e).__name__}
            # Storage degradation is not critical for readiness
    else:
        checks["storage"] = {"status": "not_configured", "provider": "local"}

    # OCR capability, without any secrets: tells operators whether image
    # papers can be read on this instance (vision API vs local ONNX models).
    try:
        from app.services.vision_ocr import availability as ocr_availability
        ocr = ocr_availability()
        ocr["status"] = "configured" if (ocr["provider"] != "none" or ocr["local_ocr"]) else "disabled"
        checks["ocr"] = ocr
    except Exception as exc:
        checks["ocr"] = {"status": "unavailable", "error": type(exc).__name__}
    
    response = {
        "status": overall_status,
        "version": "1.0.0",
        "environment": settings.ENV,
        "checks": checks,
        "maintenance": settings.MIGRATION_MAINTENANCE_MODE
    }
    
    status_code = 200 if overall_status == "ready" else 503
    from fastapi.responses import JSONResponse
    return JSONResponse(content=response, status_code=status_code)


# Version endpoint
@app.get("/version")
async def version_info():
    """Version and build information."""
    import os
    git_commit = os.environ.get("GIT_COMMIT", "unknown")
    build_time = os.environ.get("BUILD_TIME", "unknown")
    
    return {
        "version": "1.0.0",
        "environment": settings.ENV,
        "git_commit": git_commit,
        "build_time": build_time,
        "service": "smartpyq-api",
        "maintenance": settings.MIGRATION_MAINTENANCE_MODE
    }

# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Smart PYQ API",
        "version": "1.0.0",
        "docs": "/docs" if settings.ENV == "development" else "Documentation not available in production",
        "health": "/health",
        "api_prefix": "/api/v1"
    }

from fastapi.responses import FileResponse
import os

@app.get("/files/{file_path:path}")
async def serve_file(file_path: str):
    """Serve uploaded files (PDF and images) from local storage (development)."""
    import mimetypes
    # Path-traversal guard: each candidate must resolve inside its storage root.
    # os.path.abspath collapses ".." lexically, so a startswith(base + sep)
    # check blocks escape attempts like ../../etc/passwd.
    bases = [
        settings.LOCAL_STORAGE_PATH or "./storage",
        "./uploads",
        "./storage",
    ]
    for base in bases:
        base_abs = os.path.abspath(base)
        candidate = os.path.abspath(os.path.join(base_abs, file_path))
        if not candidate.startswith(base_abs + os.sep):
            continue  # traversal attempt — skip
        if os.path.isfile(candidate):
            content_type, _ = mimetypes.guess_type(candidate)
            return FileResponse(candidate, media_type=content_type or "application/octet-stream")
    return {"error": "File not found"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=settings.ENV == "development",
        log_level="info"
    )