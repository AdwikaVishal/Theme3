"""
NEXUS — Stalled Workflow Recovery
Detects and requeues workflows that have stalled or whose workers have crashed.
"""
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select

from app.db.models.models import Workflow, WorkflowStatus
from app.db.session import get_db_session
from app.observability.logging import get_logger

logger = get_logger(__name__)

STALL_THRESHOLD_MINUTES = 15


async def resume_stalled() -> None:
    """Find stalled workflows and requeue them via Celery."""
    from app.queue.tasks import run_workflow

    stall_cutoff = datetime.now(UTC) - timedelta(minutes=STALL_THRESHOLD_MINUTES)

    async with get_db_session() as db:
        result = await db.execute(
            select(Workflow).where(
                Workflow.status.in_([WorkflowStatus.RUNNING, WorkflowStatus.PENDING]),
                Workflow.updated_at < stall_cutoff,
                Workflow.retry_count < 3,
            )
        )
        stalled = result.scalars().all()

    for workflow in stalled:
        logger.warning(
            "Stalled workflow detected",
            workflow_id=str(workflow.id),
            last_update=workflow.updated_at.isoformat(),
        )
        try:
            # Requeue
            run_workflow.apply_async(
                args=[str(workflow.id), workflow.payload],
                queue="workflows",
                task_id=f"recovery-{workflow.id}",
            )
            # Increment retry count
            async with get_db_session() as db2:
                wf = await db2.get(Workflow, workflow.id)
                if wf:
                    wf.retry_count += 1
                    wf.status = WorkflowStatus.RECOVERED
                    await db2.commit()

            logger.info("Stalled workflow requeued", workflow_id=str(workflow.id))
        except Exception as e:
            logger.error("Failed to requeue stalled workflow", error=str(e), workflow_id=str(workflow.id))
