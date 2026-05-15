"""
NEXUS — Redis Streams Event Bus
Publishes and consumes events for real-time WebSocket broadcasting and inter-service communication.
"""
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

import redis.asyncio as aioredis

from app.config.settings import get_settings
from app.observability.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)

STREAM_EVENTS = "nexus:events"
STREAM_LOGS   = "nexus:logs"
CONSUMER_GROUP = "nexus-consumers"


@asynccontextmanager
async def get_redis() -> AsyncGenerator[aioredis.Redis, None]:
    """Async Redis client context manager."""
    client = aioredis.from_url(
        settings.redis.url,
        encoding="utf-8",
        decode_responses=True,
        max_connections=settings.redis.max_connections,
    )
    try:
        yield client
    finally:
        await client.aclose()


async def publish_event(event_type: str, data: dict[str, Any]) -> str:
    """Publish an event to the Redis stream."""
    import json
    async with get_redis() as r:
        msg_id = await r.xadd(
            STREAM_EVENTS,
            {
                "type": event_type,
                "data": json.dumps(data),
            },
            maxlen=settings.redis.stream_max_len,
            approximate=True,
        )
        logger.debug("Event published", type=event_type, msg_id=msg_id)
        return msg_id


async def publish_log(workflow_id: str, message: str, level: str = "info") -> None:
    """Publish a log line to the log stream for live frontend consumption."""
    import json, time
    async with get_redis() as r:
        await r.xadd(
            STREAM_LOGS,
            {
                "workflow_id": workflow_id,
                "message": message,
                "level": level,
                "ts": str(time.time()),
            },
            maxlen=settings.redis.stream_max_len,
        )


async def ensure_consumer_group() -> None:
    """Create Redis consumer group if it doesn't already exist."""
    async with get_redis() as r:
        for stream in [STREAM_EVENTS, STREAM_LOGS]:
            try:
                await r.xgroup_create(stream, CONSUMER_GROUP, id="0", mkstream=True)
                logger.info("Consumer group created", stream=stream)
            except aioredis.ResponseError as e:
                if "BUSYGROUP" not in str(e):
                    raise


async def consume_events(
    consumer_name: str,
    handler,
    batch_size: int = 10,
    block_ms: int = 5000,
) -> None:
    """
    Consume events from Redis stream in a consumer group.
    Calls handler(event_type, data) for each message.
    """
    import json
    async with get_redis() as r:
        while True:
            try:
                messages = await r.xreadgroup(
                    groupname=CONSUMER_GROUP,
                    consumername=consumer_name,
                    streams={STREAM_EVENTS: ">"},
                    count=batch_size,
                    block=block_ms,
                )
                if not messages:
                    continue

                for stream_name, stream_msgs in messages:
                    for msg_id, fields in stream_msgs:
                        try:
                            event_type = fields.get("type", "unknown")
                            data = json.loads(fields.get("data", "{}"))
                            await handler(event_type, data)
                            await r.xack(STREAM_EVENTS, CONSUMER_GROUP, msg_id)
                        except Exception as e:
                            logger.error("Event handler error", error=str(e), msg_id=msg_id)

            except Exception as e:
                logger.error("Stream consumer error", error=str(e))
                import asyncio
                await asyncio.sleep(5)
