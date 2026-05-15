"""
NEXUS — GitHub Webhook Handler
Validates X-Hub-Signature-256, handles deployment and push events.
"""
import hashlib
import hmac
import json
import uuid

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request, status

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.observability.tracing import start_span
from app.queue.redis_streams import get_redis, publish_event

router = APIRouter(prefix="/webhooks/github", tags=["webhooks"])
settings = get_settings()
logger = get_logger(__name__)

ACTIONABLE_EVENTS = {
    "deployment_status": ["failure", "error"],
    "push": [],
    "workflow_run": ["failure"],
    "check_run": ["failure"],
}


def _verify_github_signature(body: bytes, signature: str) -> bool:
    secret = settings.github.webhook_secret.get_secret_value().encode()
    expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/", status_code=status.HTTP_200_OK)
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: str = Header(default=""),
    x_github_event: str = Header(default=""),
) -> dict[str, str]:
    body = await request.body()

    if settings.is_production and not _verify_github_signature(body, x_hub_signature_256):
        raise HTTPException(status_code=403, detail="Invalid signature")

    with start_span("webhook.github", {"event": x_github_event}):
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON")

        # Check if this event is actionable
        allowed_states = ACTIONABLE_EVENTS.get(x_github_event)
        if allowed_states is None:
            return {"status": "ignored", "reason": f"event {x_github_event} not monitored"}

        state = payload.get("deployment_status", {}).get("state") or payload.get("action", "")
        if allowed_states and state not in allowed_states:
            return {"status": "ignored", "reason": f"state {state} not actionable"}

        workflow_id = str(uuid.uuid4())
        repo = payload.get("repository", {})
        normalized = {
            "source": "github",
            "event_id": str(uuid.uuid4()),
            "event_type": "deployment_failure",
            "workflow_id": workflow_id,
            "repo": repo.get("full_name"),
            "service": repo.get("name"),
            "sha": payload.get("deployment", {}).get("sha") or payload.get("after"),
            "environment": payload.get("deployment", {}).get("environment", "production"),
            "description": payload.get("deployment_status", {}).get("description", ""),
            "raw": payload,
        }

        background_tasks.add_task(_enqueue_github_workflow, workflow_id, normalized)
        return {"status": "accepted", "workflow_id": workflow_id}


async def _enqueue_github_workflow(workflow_id: str, payload: dict) -> None:
    from app.api.webhooks.pagerduty import _create_and_enqueue
    await _create_and_enqueue(workflow_id, payload)
