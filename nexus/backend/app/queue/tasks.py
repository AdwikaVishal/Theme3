"""
NEXUS — Celery Tasks
Core async-compatible tasks for workflow execution, agent dispatch, notifications, and recovery.
"""
import asyncio
import uuid
from typing import Any

from celery import Task
from celery.utils.log import get_task_logger

from app.queue.celery_app import celery_app

logger = get_task_logger(__name__)


def _run_async(coro):
    """Run async coroutine inside a Celery worker (sync context)."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            raise RuntimeError
        return loop.run_until_complete(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


@celery_app.task(
    bind=True,
    name="app.queue.tasks.run_workflow",
    max_retries=3,
    default_retry_delay=30,
    queue="workflows",
)
def run_workflow(self: Task, workflow_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Execute a full NEXUS workflow via LangGraph."""
    logger.info(f"Starting workflow: {workflow_id}")
    try:
        return _run_async(_execute_workflow(workflow_id, payload, self.request.id))
    except Exception as exc:
        logger.error(f"Workflow {workflow_id} failed: {exc}")
        try:
            raise self.retry(exc=exc, countdown=2 ** self.request.retries * 10)
        except self.MaxRetriesExceededError:
            _run_async(_move_to_dlq(workflow_id, str(exc)))
            raise


async def _execute_workflow(
    workflow_id: str, payload: dict[str, Any], celery_task_id: str
) -> dict[str, Any]:
    from app.orchestration.workflow_runner import build_workflow_graph
    from app.orchestration.state_graph import NexusWorkflowState
    from app.db.repositories.workflow_repo import WorkflowRepository
    from app.db.session import get_db_session
    from app.queue.redis_streams import publish_event

    state = NexusWorkflowState(
        workflow_id=workflow_id,
        raw_payload=payload,
        source=payload.get("source", "unknown"),
        event_id=payload.get("event_id", str(uuid.uuid4())),
    )

    async with get_db_session() as db:
        repo = WorkflowRepository(db)
        await repo.update_status(workflow_id, "running", celery_task_id=celery_task_id)

    # Publish start event to Redis Streams for WebSocket broadcast
    await publish_event("workflow.started", {
        "workflow_id": workflow_id,
        "status": "running",
    })

    graph = build_workflow_graph()
    config = {"configurable": {"thread_id": workflow_id}}
    final_state = await graph.ainvoke(state, config=config)

    async with get_db_session() as db:
        repo = WorkflowRepository(db)
        await repo.update_status(
            workflow_id,
            "completed" if final_state.is_complete else "failed",
            rca_summary=final_state.rca_summary,
            confidence=final_state.confidence,
        )

    await publish_event("workflow.completed", {
        "workflow_id": workflow_id,
        "status": "completed",
        "confidence": final_state.confidence,
    })

    return {
        "workflow_id": workflow_id,
        "status": "completed",
        "rca": final_state.rca_summary,
    }


async def _move_to_dlq(workflow_id: str, error: str) -> None:
    from app.db.repositories.dlq_repo import DLQRepository
    from app.db.session import get_db_session
    async with get_db_session() as db:
        repo = DLQRepository(db)
        await repo.add(
            workflow_id=workflow_id,
            queue_name="workflows",
            payload={"workflow_id": workflow_id},
            error=error,
        )


@celery_app.task(
    name="app.queue.tasks.heartbeat_check",
    queue="heartbeat",
    ignore_result=True,
)
def heartbeat_check() -> None:
    """Periodic task to update worker heartbeat in Redis."""
    _run_async(_do_heartbeat())


async def _do_heartbeat() -> None:
    from app.queue.redis_streams import get_redis
    async with get_redis() as r:
        await r.set("nexus:heartbeat:worker", "alive", ex=60)


@celery_app.task(
    name="app.queue.tasks.recover_stalled_workflows",
    queue="heartbeat",
    ignore_result=True,
)
def recover_stalled_workflows() -> None:
    """Find and re-queue stalled workflows."""
    _run_async(_do_recover())


async def _do_recover() -> None:
    from app.recovery.workflow_resumer import resume_stalled
    await resume_stalled()


@celery_app.task(
    name="app.queue.tasks.send_notification",
    queue="notifications",
    max_retries=5,
    default_retry_delay=10,
)
def send_notification(channel: str, message: str) -> None:
    _run_async(_do_notify(channel, message))


async def _do_notify(channel: str, message: str) -> None:
    from app.tools.slack_tools import post_incident_message
    await post_incident_message(message, channel=channel)
