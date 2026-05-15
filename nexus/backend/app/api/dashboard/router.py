"""
NEXUS — Dashboard API
Aggregated stats and incident explorer for the frontend.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.models import IncidentMemory, Workflow, WorkflowStatus
from app.db.session import get_db
from app.memory.episodic_memory import get_recent_incidents
from app.memory.semantic_memory import search_similar_incidents

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats")
async def get_stats(db: AsyncSession = Depends(get_db)):
    """Get high-level platform statistics."""
    total = await db.scalar(select(func.count()).select_from(Workflow)) or 0
    running = await db.scalar(
        select(func.count()).select_from(Workflow).where(Workflow.status == WorkflowStatus.RUNNING)
    ) or 0
    completed = await db.scalar(
        select(func.count()).select_from(Workflow).where(Workflow.status == WorkflowStatus.COMPLETED)
    ) or 0
    failed = await db.scalar(
        select(func.count()).select_from(Workflow).where(Workflow.status == WorkflowStatus.FAILED)
    ) or 0

    avg_confidence = await db.scalar(
        select(func.avg(Workflow.confidence)).select_from(Workflow)
        .where(Workflow.confidence.isnot(None))
    )

    return {
        "total_workflows": total,
        "running": running,
        "completed": completed,
        "failed": failed,
        "avg_confidence": round(float(avg_confidence or 0), 3),
        "success_rate": round(completed / total, 3) if total else 0,
    }


@router.get("/incidents")
async def list_incidents(limit: int = Query(default=20, le=100)):
    """Recent incidents from episodic memory."""
    return await get_recent_incidents(limit=limit)


@router.get("/search")
async def search_incidents(
    q: str = Query(..., min_length=3),
    limit: int = Query(default=10, le=50),
):
    """Semantic search over past incidents."""
    return await search_similar_incidents(query=q, limit=limit)
