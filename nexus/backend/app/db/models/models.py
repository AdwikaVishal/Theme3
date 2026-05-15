"""
NEXUS — Core Database Models (SQLAlchemy 2.0, typed, async-ready)
"""
import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.models.base import Base, TimestampMixin, UUIDMixin


# ─── Enums ────────────────────────────────────────────────────────────────────

class WorkflowStatus(str, Enum):
    PENDING    = "pending"
    RUNNING    = "running"
    PAUSED     = "paused"
    WAITING    = "waiting_approval"
    COMPLETED  = "completed"
    FAILED     = "failed"
    RECOVERED  = "recovered"
    CANCELLED  = "cancelled"


class TaskStatus(str, Enum):
    QUEUED     = "queued"
    RUNNING    = "running"
    COMPLETED  = "completed"
    FAILED     = "failed"
    RETRYING   = "retrying"
    SKIPPED    = "skipped"
    DEAD       = "dead"


class IncidentSeverity(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class AgentType(str, Enum):
    ORCHESTRATOR   = "orchestrator"
    METRICS        = "metrics_agent"
    ERROR          = "error_agent"
    DEPLOY         = "deploy_agent"
    RUNBOOK        = "runbook_agent"
    SYNTHESIS      = "synthesis_agent"
    COMMUNICATIONS = "communications_agent"
    RECOVERY       = "recovery_agent"
    POSTMORTEM     = "postmortem_agent"


# ─── Workflow ─────────────────────────────────────────────────────────────────

class Workflow(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "workflows"

    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(64), nullable=False)  # pagerduty|github|datadog|slack
    external_id: Mapped[str | None] = mapped_column(String(256), index=True)
    status: Mapped[WorkflowStatus] = mapped_column(
        String(32), default=WorkflowStatus.PENDING, nullable=False, index=True
    )
    severity: Mapped[IncidentSeverity | None] = mapped_column(String(8))
    confidence: Mapped[float | None] = mapped_column(Float)
    rca_summary: Mapped[str | None] = mapped_column(Text)
    action_taken: Mapped[str | None] = mapped_column(String(256))
    langgraph_thread_id: Mapped[str | None] = mapped_column(String(256), index=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(256))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    state_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict)
    metadata_: Mapped[dict] = mapped_column(JSONB, default=dict, name="metadata")
    started_at: Mapped[datetime | None] = mapped_column()
    completed_at: Mapped[datetime | None] = mapped_column()
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    worker_id: Mapped[str | None] = mapped_column(String(128))

    def to_dict(self, full: bool = False) -> dict[str, Any]:
        data = {
            "id": str(self.id),
            "title": self.title,
            "description": self.description,
            "source": self.source,
            "external_id": self.external_id,
            "status": self.status,
            "severity": self.severity,
            "confidence": self.confidence,
            "rca_summary": self.rca_summary,
            "action_taken": self.action_taken,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "retry_count": self.retry_count,
        }
        if full:
            data["tasks"] = [
                {
                    "id": str(t.id),
                    "name": t.name,
                    "agent_type": t.agent_type,
                    "status": t.status,
                    "error": t.error,
                    "output": t.output_data,
                }
                for t in self.tasks
            ]
            data["tool_calls"] = [
                {
                    "tool": tc.tool_name,
                    "success": tc.success,
                    "duration": tc.duration_ms,
                }
                for tc in self.tool_calls
            ]
        return data

    # Relationships
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan"
    )
    tool_calls: Mapped[list["ToolCall"]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan"
    )
    spans: Mapped[list["Span"]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_workflows_status_created", "status", "created_at"),
        Index("ix_workflows_source_external", "source", "external_id"),
    )


# ─── Task ─────────────────────────────────────────────────────────────────────

class Task(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "tasks"

    workflow_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), index=True
    )
    agent_type: Mapped[AgentType] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    status: Mapped[TaskStatus] = mapped_column(
        String(32), default=TaskStatus.QUEUED, nullable=False, index=True
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(256))
    input_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    output_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=3)
    started_at: Mapped[datetime | None] = mapped_column()
    completed_at: Mapped[datetime | None] = mapped_column()
    duration_ms: Mapped[int | None] = mapped_column(Integer)

    workflow: Mapped["Workflow"] = relationship(back_populates="tasks")


# ─── ToolCall ─────────────────────────────────────────────────────────────────

class ToolCall(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "tool_calls"

    workflow_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    agent_type: Mapped[str] = mapped_column(String(64), nullable=False)
    tool_name: Mapped[str] = mapped_column(String(256), nullable=False)
    input_args: Mapped[dict] = mapped_column(JSONB, default=dict)
    output: Mapped[dict] = mapped_column(JSONB, default=dict)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    error: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    cost_tokens: Mapped[int | None] = mapped_column(Integer)

    workflow: Mapped["Workflow"] = relationship(back_populates="tool_calls")


# ─── Span ─────────────────────────────────────────────────────────────────────

class Span(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "spans"

    workflow_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), index=True
    )
    trace_id: Mapped[str] = mapped_column(String(64), index=True)
    span_id: Mapped[str] = mapped_column(String(32))
    parent_span_id: Mapped[str | None] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), default="internal")
    attributes: Mapped[dict] = mapped_column(JSONB, default=dict)
    events: Mapped[list] = mapped_column(JSONB, default=list)
    status: Mapped[str] = mapped_column(String(16), default="ok")
    start_time: Mapped[datetime] = mapped_column()
    end_time: Mapped[datetime | None] = mapped_column()
    duration_ms: Mapped[int | None] = mapped_column(Integer)

    workflow: Mapped["Workflow"] = relationship(back_populates="spans")

    __table_args__ = (Index("ix_spans_trace_span", "trace_id", "span_id"),)


# ─── DeadLetterQueue ──────────────────────────────────────────────────────────

class DeadLetterQueue(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "dead_letter_queue"

    workflow_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    queue_name: Mapped[str] = mapped_column(String(128), nullable=False)
    message_id: Mapped[str | None] = mapped_column(String(256))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    error: Mapped[str] = mapped_column(Text, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    exhausted: Mapped[bool] = mapped_column(Boolean, default=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)


# ─── IncidentMemory ───────────────────────────────────────────────────────────

class IncidentMemory(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "incident_memory"

    workflow_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    rca: Mapped[str | None] = mapped_column(Text)
    action_taken: Mapped[str | None] = mapped_column(String(256))
    outcome: Mapped[str | None] = mapped_column(String(64))
    severity: Mapped[str | None] = mapped_column(String(8))
    tags: Mapped[list] = mapped_column(JSONB, default=list)
    embedding_id: Mapped[str | None] = mapped_column(String(64))  # Qdrant point id
    qdrant_collection: Mapped[str | None] = mapped_column(String(64))
    metadata_: Mapped[dict] = mapped_column(JSONB, default=dict, name="metadata")

    __table_args__ = (Index("ix_incident_memory_tags", "tags", postgresql_using="gin"),)
