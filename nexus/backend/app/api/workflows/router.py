"""
NEXUS — Workflow API Routes
CRUD + live stream endpoints for frontend dashboard.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.workflow_repo import WorkflowRepository
from app.db.session import get_db
from app.observability.logging import get_logger
from app.queue.redis_streams import publish_event
from app.queue.tasks import run_workflow

router = APIRouter(prefix="/workflows", tags=["workflows"])
logger = get_logger(__name__)


class TriggerWorkflowRequest(BaseModel):
    source: str = "manual"
    title: str
    service: str
    severity: str = "P3"
    payload: dict[str, Any] = {}


class ApproveActionRequest(BaseModel):
    approved: bool
    approver: str
    notes: str = ""


@router.post("/", status_code=status.HTTP_202_ACCEPTED)
async def trigger_workflow(
    body: TriggerWorkflowRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Manually trigger a NEXUS workflow."""
    workflow_id = str(uuid.uuid4())
    repo = WorkflowRepository(db)

    payload = {
        "source": body.source,
        "event_id": str(uuid.uuid4()),
        "event_type": "manual_trigger",
        "workflow_id": workflow_id,
        "title": body.title,
        "service": body.service,
        "severity": body.severity,
        **body.payload,
    }

    await repo.create(
        workflow_id=workflow_id,
        title=body.title,
        source=body.source,
        payload=payload,
    )

    run_workflow.apply_async(args=[workflow_id, payload], queue="workflows")
    await publish_event("workflow.queued", {"workflow_id": workflow_id})

    logger.info("Manual workflow triggered", workflow_id=workflow_id)
    return {"workflow_id": workflow_id, "status": "queued"}


@router.get("/")
async def list_workflows(
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0),
    status_filter: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List all workflows with optional status filter."""
    repo = WorkflowRepository(db)
    workflows, total = await repo.list_all(
        limit=limit, offset=offset, status=status_filter
    )
    return {
        "total": total,
        "workflows": [w.to_dict() for w in workflows],
    }


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Get full workflow detail including tasks, tool calls, and spans."""
    repo = WorkflowRepository(db)
    workflow = await repo.get_with_relations(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow.to_dict(full=True)


@router.post("/{workflow_id}/approve")
async def approve_action(
    workflow_id: str,
    body: ApproveActionRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Human approval gate for high-risk actions."""
    repo = WorkflowRepository(db)
    workflow = await repo.get(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    await repo.set_approval(workflow_id, approved=body.approved, approver=body.approver)
    await publish_event("workflow.approved", {
        "workflow_id": workflow_id,
        "approved": body.approved,
        "approver": body.approver,
    })
    return {"status": "recorded", "approved": str(body.approved)}


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Cancel a running workflow."""
    repo = WorkflowRepository(db)
    await repo.update_status(workflow_id, "cancelled")
    await publish_event("workflow.cancelled", {"workflow_id": workflow_id})
