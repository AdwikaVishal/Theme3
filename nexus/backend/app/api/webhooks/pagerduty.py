"""
NEXUS — PagerDuty Webhook Handler
Validates HMAC signature, deduplicates, publishes to Redis Stream, enqueues workflow.
"""
import hashlib
import hmac
import json
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request, status

from app.config.settings import get_settings
from app.db.repositories.workflow_repo import WorkflowRepository
from app.db.session import get_db_session
from app.observability.logging import get_logger
from app.observability.tracing import start_span
from app.queue.redis_streams import get_redis, publish_event

router = APIRouter(prefix="/webhooks/pagerduty", tags=["webhooks"])
settings = get_settings()
logger = get_logger(__name__)


def _verify_pagerduty_signature(body: bytes, signature: str) -> bool:
    """Validate PagerDuty HMAC-SHA256 webhook signature."""
    secret = settings.pagerduty.webhook_secret.get_secret_value().encode()
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(f"v1={expected}", signature)


async def _is_duplicate(event_id: str) -> bool:
    """Check Redis for duplicate event within 24h idempotency window."""
    key = f"nexus:dedup:pagerduty:{event_id}"
    async with get_redis() as r:
        exists = await r.get(key)
        if exists:
            return True
        await r.setex(key, 86400, "1")
        return False


@router.post("/", status_code=status.HTTP_200_OK)
async def pagerduty_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_pagerduty_signature: str = Header(default=""),
) -> dict[str, str]:
    """
    Receive PagerDuty webhook events.
    - Validates HMAC signature
    - Deduplicates via Redis
    - Returns HTTP 200 immediately
    - Enqueues LangGraph workflow asynchronously
    """
    body = await request.body()

    # Signature verification
    if settings.is_production:
        if not _verify_pagerduty_signature(body, x_pagerduty_signature):
            logger.warning("PagerDuty signature verification failed")
            raise HTTPException(status_code=403, detail="Invalid signature")

    with start_span("webhook.pagerduty", {"source": "pagerduty"}):
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON")

        messages = payload.get("messages", [])
        queued: list[str] = []

        for message in messages:
            event = message.get("event", {})
            event_id = message.get("id", str(uuid.uuid4()))

            # Idempotency check
            if await _is_duplicate(event_id):
                logger.info("Duplicate PagerDuty event skipped", event_id=event_id)
                continue

            event_type = event.get("event_type", "unknown")

            # Only process actionable events
            if event_type not in ("incident.triggered", "incident.acknowledged", "incident.escalated"):
                continue

            incident = event.get("data", {}).get("incident", {})
            workflow_id = str(uuid.uuid4())

            normalized_payload = {
                "source": "pagerduty",
                "event_id": event_id,
                "event_type": event_type,
                "workflow_id": workflow_id,
                "incident_id": incident.get("id"),
                "title": incident.get("title", "PagerDuty Incident"),
                "severity": incident.get("urgency", "high"),
                "service": incident.get("service", {}).get("summary", "unknown"),
                "status": incident.get("status"),
                "html_url": incident.get("html_url"),
                "raw": message,
            }

            # Create workflow record in DB
            background_tasks.add_task(_create_and_enqueue, workflow_id, normalized_payload)
            queued.append(workflow_id)

        return {"status": "accepted", "workflows_queued": str(len(queued))}


async def _create_and_enqueue(workflow_id: str, payload: dict[str, Any]) -> None:
    """Create DB record and enqueue Celery task."""
    from app.db.models.models import WorkflowStatus
    from app.queue.tasks import run_workflow

    async with get_db_session() as db:
        repo = WorkflowRepository(db)
        await repo.create(
            workflow_id=workflow_id,
            title=payload.get("title", "PagerDuty Incident"),
            source="pagerduty",
            external_id=payload.get("incident_id"),
            payload=payload,
        )

    await publish_event("workflow.queued", {"workflow_id": workflow_id, "source": "pagerduty"})
    run_workflow.apply_async(args=[workflow_id, payload], queue="workflows")
    logger.info("Workflow enqueued", workflow_id=workflow_id, source="pagerduty")
