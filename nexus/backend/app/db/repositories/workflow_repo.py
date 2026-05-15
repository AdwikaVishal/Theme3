"""
NEXUS — Workflow Repository
Async SQLAlchemy repository pattern for the Workflow model.
"""
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.models import Workflow, WorkflowStatus
from app.observability.logging import get_logger

logger = get_logger(__name__)


class WorkflowRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(
        self,
        workflow_id: str,
        title: str,
        source: str,
        payload: dict[str, Any],
        external_id: str | None = None,
    ) -> Workflow:
        workflow = Workflow(
            id=uuid.UUID(workflow_id),
            title=title,
            source=source,
            external_id=external_id,
            payload=payload,
            status=WorkflowStatus.PENDING,
        )
        self.db.add(workflow)
        await self.db.flush()
        return workflow

    async def get(self, workflow_id: str) -> Workflow | None:
        result = await self.db.execute(
            select(Workflow).where(Workflow.id == uuid.UUID(workflow_id))
        )
        return result.scalar_one_or_none()

    async def get_with_relations(self, workflow_id: str) -> Workflow | None:
        result = await self.db.execute(
            select(Workflow)
            .options(
                selectinload(Workflow.tasks),
                selectinload(Workflow.tool_calls),
                selectinload(Workflow.spans),
            )
            .where(Workflow.id == uuid.UUID(workflow_id))
        )
        return result.scalar_one_or_none()

    async def list_all(
        self,
        limit: int = 20,
        offset: int = 0,
        status: str | None = None,
    ) -> tuple[list[Workflow], int]:
        query = select(Workflow)
        count_query = select(func.count()).select_from(Workflow)

        if status:
            query = query.where(Workflow.status == status)
            count_query = count_query.where(Workflow.status == status)

        query = query.order_by(Workflow.created_at.desc()).offset(offset).limit(limit)

        result = await self.db.execute(query)
        count_result = await self.db.execute(count_query)

        return result.scalars().all(), count_result.scalar() or 0

    async def update_status(
        self,
        workflow_id: str,
        status: str,
        celery_task_id: str | None = None,
        rca_summary: str | None = None,
        confidence: float | None = None,
    ) -> None:
        workflow = await self.get(workflow_id)
        if not workflow:
            logger.warning("Workflow not found for status update", workflow_id=workflow_id)
            return

        workflow.status = WorkflowStatus(status)
        if celery_task_id:
            workflow.celery_task_id = celery_task_id
        if rca_summary is not None:
            workflow.rca_summary = rca_summary
        if confidence is not None:
            workflow.confidence = confidence

        from datetime import UTC, datetime
        if status == "running" and not workflow.started_at:
            workflow.started_at = datetime.now(UTC)
        if status in ("completed", "failed", "cancelled"):
            workflow.completed_at = datetime.now(UTC)

        await self.db.flush()

    async def set_approval(
        self, workflow_id: str, approved: bool, approver: str
    ) -> None:
        workflow = await self.get(workflow_id)
        if workflow:
            if not workflow.state_snapshot:
                workflow.state_snapshot = {}
            workflow.state_snapshot["approval"] = {
                "approved": approved,
                "approver": approver,
            }
            await self.db.flush()
