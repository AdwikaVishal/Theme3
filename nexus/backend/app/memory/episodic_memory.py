"""
NEXUS — Episodic Memory (PostgreSQL)
Stores completed incident records with full context for future retrieval and learning.
"""
from typing import TYPE_CHECKING, Any

from app.db.models.models import IncidentMemory
from app.db.session import get_db_session
from app.memory.semantic_memory import store_incident_embedding
from app.observability.logging import get_logger

if TYPE_CHECKING:
    from app.orchestration.state_graph import NexusWorkflowState

logger = get_logger(__name__)


async def store_incident(state: "NexusWorkflowState") -> None:
    """Persist a completed incident to PostgreSQL and index in Qdrant."""
    classification = state.classification
    severity = classification.severity if classification else "P3"
    service = classification.affected_service if classification else "unknown"

    summary = (
        f"[{severity}] {classification.event_type if classification else 'incident'} "
        f"on {service}: {state.rca_summary[:300]}"
    )

    # Store embedding in Qdrant
    embedding_id = None
    try:
        embedding_id = await store_incident_embedding(
            workflow_id=state.workflow_id,
            summary=summary,
            metadata={
                "severity": severity,
                "service": service,
                "action": state.decision.action if state.decision else "unknown",
                "confidence": state.confidence,
            },
        )
    except Exception as e:
        logger.warning("Failed to store incident embedding", error=str(e))

    # Store in PostgreSQL
    async with get_db_session() as db:
        record = IncidentMemory(
            workflow_id=state.workflow_id,  # type: ignore[arg-type]
            title=f"[{severity}] {service} incident",
            summary=summary,
            rca=state.rca_summary,
            action_taken=state.decision.action if state.decision else None,
            outcome="resolved" if state.is_complete else "failed",
            severity=severity,
            tags=[service, severity, classification.event_type if classification else "unknown"],
            embedding_id=embedding_id,
            qdrant_collection="incidents",
        )
        db.add(record)
        await db.commit()

    logger.info("Incident stored in episodic memory", workflow_id=state.workflow_id)


async def get_recent_incidents(limit: int = 20) -> list[dict[str, Any]]:
    """Retrieve the N most recent incidents from PostgreSQL."""
    from sqlalchemy import select, desc
    async with get_db_session() as db:
        result = await db.execute(
            select(IncidentMemory)
            .order_by(desc(IncidentMemory.created_at))
            .limit(limit)
        )
        records = result.scalars().all()
        return [
            {
                "id": str(r.id),
                "title": r.title,
                "summary": r.summary,
                "severity": r.severity,
                "action_taken": r.action_taken,
                "outcome": r.outcome,
                "tags": r.tags,
                "created_at": r.created_at.isoformat(),
            }
            for r in records
        ]
