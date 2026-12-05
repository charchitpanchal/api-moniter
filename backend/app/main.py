import uuid
import time
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import settings
from app.core.encryption import validate_encryption_config
from app.api.routes import auth, monitored_apis, incidents, notifications
from app.monitoring.scheduler import start_scheduler, stop_scheduler
from app.exceptions.handlers import register_exception_handlers
from app.db.database import SessionLocal
from app.cache.client import redis_client

logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_encryption_config()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title=settings.app_name,
    description=(
        "A production-ready SaaS backend that monitors external APIs, detects "
        "outages, manages incident lifecycles, and uses AI to explain root "
        "causes and recommend fixes. Built with FastAPI, PostgreSQL, Redis, "
        "and an LLM-powered analysis layer."
    ),
    version="2.0.0",
    debug=settings.debug,
    lifespan=lifespan,
    contact={"name": "Charchit Panchal", "url": "https://github.com/charchitpanchal/api-moniter"},
)

# 1. Security Headers & Request Tracing Middleware
@app.middleware("http")
async def security_and_tracing_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    start_time = time.perf_counter()

    response = await call_next(request)

    process_time = (time.perf_counter() - start_time) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = f"{process_time:.2f}ms"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    return response


# 2. CORS Middleware
origins = [origin.strip() for origin in settings.allowed_origins.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(auth.router)
app.include_router(monitored_apis.router)
app.include_router(incidents.router)
app.include_router(notifications.router)


@app.get("/health", tags=["Health"])
async def health_check():
    """Liveness check — is the app process alive."""
    return {"status": "ok", "environment": settings.environment, "version": "2.0.0"}


@app.get("/ready", tags=["Health"])
async def readiness_check():
    """
    Readiness check — verifies the app can actually serve traffic right now
    by confirming PostgreSQL and Redis are reachable.
    """
    checks = {"database": False, "redis": False}
    errors: dict[str, str] = {}

    db = None
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception as exc:
        logger.warning(f"Readiness database check failed: {type(exc).__name__}: {exc}")
        errors["database"] = f"{type(exc).__name__}: database connection failed"
    finally:
        if db is not None:
            db.close()

    try:
        await redis_client.ping()
        checks["redis"] = True
    except Exception as exc:
        logger.warning(f"Readiness Redis check failed: {type(exc).__name__}: {exc}")
        errors["redis"] = f"{type(exc).__name__}: {str(exc) or 'redis connection failed'}"

    all_ready = all(checks.values())
    status_code = 200 if all_ready else 503

    payload: dict = {"ready": all_ready, "checks": checks}
    if errors:
        payload["errors"] = errors

    return JSONResponse(
        status_code=status_code,
        content=payload,
    )
