"""
NEXUS — DLQ Repository
"""
import uuid
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.models import DeadLetterQueue


class DLQRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add(
        self,
        workflow_id: str,
        queue_name: str,
        payload: dict[str, Any],
        error: str,
        task_id: str | None = None,
    ) -> DeadLetterQueue:
        entry = DeadLetterQueue(
            workflow_id=uuid.UUID(workflow_id) if workflow_id else None,
            task_id=uuid.UUID(task_id) if task_id else None,
            queue_name=queue_name,
            payload=payload,
            error=error,
        )
        self.db.add(entry)
        await self.db.flush()
        return entry
