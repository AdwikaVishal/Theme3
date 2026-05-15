"""
NEXUS — WebSocket Manager
Live broadcast of workflow events, agent status, logs, and traces to all connected clients.
"""
import asyncio
import json
from collections import defaultdict
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from app.observability.logging import get_logger

logger = get_logger(__name__)


class ConnectionManager:
    """
    Manages active WebSocket connections.
    Supports per-workflow and broadcast subscriptions.
    """

    def __init__(self) -> None:
        # workflow_id -> set of WebSocket connections
        self._workflow_connections: dict[str, set[WebSocket]] = defaultdict(set)
        # Global broadcast connections (dashboard overview)
        self._global_connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket, workflow_id: str | None = None) -> None:
        await ws.accept()
        async with self._lock:
            if workflow_id:
                self._workflow_connections[workflow_id].add(ws)
                logger.info("WS connected", workflow_id=workflow_id)
            else:
                self._global_connections.add(ws)
                logger.info("WS global connected")

    async def disconnect(self, ws: WebSocket, workflow_id: str | None = None) -> None:
        async with self._lock:
            if workflow_id:
                self._workflow_connections[workflow_id].discard(ws)
            else:
                self._global_connections.discard(ws)

    async def send_to_workflow(self, workflow_id: str, data: dict[str, Any]) -> None:
        """Send message to all connections subscribed to a workflow."""
        message = json.dumps(data)
        dead: set[WebSocket] = set()

        connections = self._workflow_connections.get(workflow_id, set()).copy()
        for ws in connections:
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)

        if dead:
            async with self._lock:
                self._workflow_connections[workflow_id] -= dead

    async def broadcast(self, data: dict[str, Any]) -> None:
        """Broadcast to all global dashboard connections."""
        message = json.dumps(data)
        dead: set[WebSocket] = set()

        for ws in self._global_connections.copy():
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)

        if dead:
            async with self._lock:
                self._global_connections -= dead

    async def emit(self, event_type: str, data: dict[str, Any]) -> None:
        """Route a Redis stream event to the appropriate WS connections."""
        workflow_id = data.get("workflow_id")

        payload = {"type": event_type, **data}

        # Always broadcast to global dashboard
        await self.broadcast(payload)

        # Also send to workflow-specific subscribers
        if workflow_id:
            await self.send_to_workflow(workflow_id, payload)


# Singleton
ws_manager = ConnectionManager()


async def redis_stream_to_websocket() -> None:
    """
    Background task: consumes Redis stream events and forwards to WebSocket clients.
    Run this as a background task in FastAPI startup.
    """
    from app.queue.redis_streams import consume_events
    import socket

    consumer_name = f"ws-{socket.gethostname()}"
    logger.info("Starting WebSocket Redis stream consumer", consumer=consumer_name)

    async def handler(event_type: str, data: dict[str, Any]) -> None:
        await ws_manager.emit(event_type, data)

    await consume_events(consumer_name=consumer_name, handler=handler)
