"""
NEXUS — Health Check Router
"""
from datetime import UTC, datetime

from fastapi import APIRouter
from fastapi.responses import ORJSONResponse

from app.config.settings import get_settings

router = APIRouter(prefix="/health", tags=["health"])
settings = get_settings()
_start_time = datetime.now(UTC)


@router.get("/")
async def health() -> ORJSONResponse:
    uptime = (datetime.now(UTC) - _start_time).total_seconds()
    return ORJSONResponse({
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "uptime_seconds": uptime,
        "timestamp": datetime.now(UTC).isoformat(),
    })


@router.get("/ready")
async def readiness() -> ORJSONResponse:
    """Kubernetes readiness probe — checks DB + Redis connectivity."""
    checks: dict[str, str] = {}

    # Check DB
    try:
        from app.db.session import async_engine
        async with async_engine.connect() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = f"error: {e}"

    # Check Redis
    try:
        from app.queue.redis_streams import get_redis
        async with get_redis() as r:
            await r.ping()
        checks["redis"] = "ok"
    except Exception as e:
        checks["redis"] = f"error: {e}"

    all_ok = all(v == "ok" for v in checks.values())
    return ORJSONResponse(
        {"status": "ready" if all_ok else "degraded", "checks": checks},
        status_code=200 if all_ok else 503,
    )
