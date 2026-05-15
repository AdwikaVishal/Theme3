"""
NEXUS — FastAPI Application Entry Point
Lifespan management, router registration, CORS, WebSocket endpoints, and health checks.
"""
import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from app.config.settings import get_settings
from app.observability.logging import configure_logging, get_logger
from app.observability.tracing import setup_tracing

settings = get_settings()
configure_logging()
logger = get_logger(__name__)


# ─── Lifespan ─────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application startup and shutdown lifecycle."""
    logger.info("NEXUS starting up", version=settings.app_version, env=settings.environment)

    # Initialize DB tables (use Alembic in production)
    from app.db.session import init_db, close_db
    await init_db()

    # Ensure Redis consumer group exists
    from app.queue.redis_streams import ensure_consumer_group
    await ensure_consumer_group()

    # Ensure Qdrant collections exist
    from app.memory.semantic_memory import ensure_collections
    await ensure_collections()

    # Start Redis → WebSocket forwarding background task
    from app.core.websocket_manager import redis_stream_to_websocket
    ws_task = asyncio.create_task(redis_stream_to_websocket())

    logger.info("NEXUS ready")
    yield

    # Shutdown
    ws_task.cancel()
    try:
        await ws_task
    except asyncio.CancelledError:
        pass
    await close_db()
    logger.info("NEXUS shutdown complete")


# ─── App Factory ──────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title="NEXUS API",
        description="Autonomous Operations Intelligence Platform",
        version=settings.app_version,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        default_response_class=ORJSONResponse,
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # OpenTelemetry
    setup_tracing(app)

    # ─── Routers ──────────────────────────────────────────────────────────────
    from app.api.webhooks.pagerduty import router as pd_router
    from app.api.webhooks.github import router as gh_router
    from app.api.workflows.router import router as workflow_router
    from app.api.dashboard.router import router as dashboard_router
    from app.api.health.router import router as health_router

    prefix = settings.api_prefix
    app.include_router(health_router)
    app.include_router(pd_router, prefix=prefix)
    app.include_router(gh_router, prefix=prefix)
    app.include_router(workflow_router, prefix=prefix)
    app.include_router(dashboard_router, prefix=prefix)

    # ─── WebSocket Endpoints ──────────────────────────────────────────────────
    from app.core.websocket_manager import ws_manager

    @app.websocket("/ws")
    async def websocket_global(ws: WebSocket):
        """Global dashboard WebSocket — receives all events."""
        await ws_manager.connect(ws)
        try:
            while True:
                await ws.receive_text()  # keep-alive ping handling
        except WebSocketDisconnect:
            await ws_manager.disconnect(ws)

    @app.websocket("/ws/workflow/{workflow_id}")
    async def websocket_workflow(ws: WebSocket, workflow_id: str):
        """Per-workflow WebSocket — receives events for a specific workflow."""
        await ws_manager.connect(ws, workflow_id=workflow_id)
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            await ws_manager.disconnect(ws, workflow_id=workflow_id)

    return app


app = create_app()
