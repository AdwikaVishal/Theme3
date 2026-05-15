"""
NEXUS — Semantic Memory (Qdrant)
Stores and retrieves incident embeddings for contextual similarity search.
"""
import uuid
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.config.settings import get_settings
from app.observability.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)


def _get_qdrant() -> AsyncQdrantClient:
    kwargs: dict[str, Any] = {
        "host": settings.qdrant.host,
        "port": settings.qdrant.port,
    }
    if settings.qdrant.api_key:
        kwargs["api_key"] = settings.qdrant.api_key.get_secret_value()
    return AsyncQdrantClient(**kwargs)


async def _embed(text: str) -> list[float]:
    """Generate embeddings via Anthropic (or a local model)."""
    import anthropic
    # NOTE: Anthropic doesn't natively support embeddings yet.
    # TODO: Replace with your preferred embedding provider (OpenAI, Voyage, etc.)
    # Using a deterministic hash-based placeholder for demo.
    import hashlib, struct
    h = hashlib.sha512(text.encode()).digest()
    floats = [struct.unpack("f", h[i:i+4])[0] for i in range(0, min(len(h), settings.qdrant.vector_size * 4), 4)]
    # Normalize
    norm = sum(x**2 for x in floats) ** 0.5 or 1.0
    return [x / norm for x in floats[:settings.qdrant.vector_size]]


async def ensure_collections() -> None:
    """Create Qdrant collections if they don't exist.

    Non-fatal: logs a warning if Qdrant is unreachable (e.g. local dev
    without the vector DB running). Semantic search will be unavailable
    until Qdrant comes online and the app is restarted.
    """
    try:
        client = _get_qdrant()
        for collection in [
            settings.qdrant.collection_incidents,
            settings.qdrant.collection_runbooks,
        ]:
            existing = await client.get_collections()
            names = [c.name for c in existing.collections]
            if collection not in names:
                await client.create_collection(
                    collection_name=collection,
                    vectors_config=VectorParams(
                        size=settings.qdrant.vector_size,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info("Qdrant collection created", collection=collection)
        logger.info("Qdrant collections verified")
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Qdrant unavailable — semantic memory disabled. "
            "Start Qdrant and restart the server to enable vector search.",
            error=str(exc),
        )


async def store_incident_embedding(
    workflow_id: str,
    summary: str,
    metadata: dict[str, Any],
) -> str:
    """Store an incident embedding in Qdrant."""
    client = _get_qdrant()
    vector = await _embed(summary)
    point_id = str(uuid.uuid4())

    await client.upsert(
        collection_name=settings.qdrant.collection_incidents,
        points=[
            PointStruct(
                id=point_id,
                vector=vector,
                payload={
                    "workflow_id": workflow_id,
                    "summary": summary[:1000],
                    **metadata,
                },
            )
        ],
    )
    logger.info("Incident embedding stored", workflow_id=workflow_id)
    return point_id


async def search_similar_incidents(
    query: str,
    limit: int = 5,
    severity_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Search for similar past incidents by semantic similarity."""
    client = _get_qdrant()
    vector = await _embed(query)

    query_filter = None
    if severity_filter:
        query_filter = Filter(
            must=[FieldCondition(key="severity", match=MatchValue(value=severity_filter))]
        )

    results = await client.search(
        collection_name=settings.qdrant.collection_incidents,
        query_vector=vector,
        limit=limit,
        query_filter=query_filter,
        with_payload=True,
    )

    return [
        {
            "score": r.score,
            "workflow_id": r.payload.get("workflow_id"),
            "summary": r.payload.get("summary"),
            **{k: v for k, v in (r.payload or {}).items() if k not in ("summary",)},
        }
        for r in results
    ]
