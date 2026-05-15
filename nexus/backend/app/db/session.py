"""
NEXUS — Async Database Session Factory
SQLAlchemy 2.0 async engine with connection pooling and lifecycle management.
"""
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.config.settings import get_settings
from app.observability.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

# ─── Engine ───────────────────────────────────────────────────────────────────

def _make_engine(use_null_pool: bool = False) -> AsyncEngine:
    """Create async SQLAlchemy engine. Use NullPool for migrations/scripts."""
    pool_kwargs: dict = (
        {"poolclass": NullPool}
        if use_null_pool
        else {
            "pool_size": settings.db.pool_size,
            "max_overflow": settings.db.max_overflow,
            "pool_timeout": settings.db.pool_timeout,
            "pool_pre_ping": True,
            "pool_recycle": 1800,
        }
    )
    return create_async_engine(
        settings.db.async_url,
        echo=settings.db.echo,
        **pool_kwargs,
    )


async_engine: AsyncEngine = _make_engine()

# ─── Session Factory ───────────────────────────────────────────────────────────

AsyncSessionFactory = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


@asynccontextmanager
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Context manager for DB sessions with automatic commit/rollback."""
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: yields an async DB session."""
    async with get_db_session() as session:
        yield session


async def init_db() -> None:
    """Initialize database — create all tables (use Alembic in production)."""
    from app.db.models.base import Base  # avoid circular imports

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized")


async def close_db() -> None:
    """Dispose engine connections on shutdown."""
    await async_engine.dispose()
    logger.info("Database engine disposed")
