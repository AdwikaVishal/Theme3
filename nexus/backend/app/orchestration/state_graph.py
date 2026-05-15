"""
NEXUS — LangGraph Workflow State Schema
Typed state definition shared across all nodes in the StateGraph.
"""
import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class WorkflowNode(str, Enum):
    CLASSIFY_EVENT       = "classify_event"
    BUILD_TASK_GRAPH     = "build_task_graph"
    DISPATCH_AGENTS      = "dispatch_agents"
    SYNTHESIS            = "synthesis"
    DECISION             = "decision"
    EXECUTE_ACTION       = "execute_action"
    COMMUNICATIONS       = "communications"
    RECOVERY             = "recovery"
    POSTMORTEM           = "postmortem"
    COMPLETE             = "complete"



class EventClassification(BaseModel):
    event_type: str
    severity: str  # P1-P4
    affected_service: str
    region: str | None = None
    environment: str | None = None
    confidence: float = 0.0
    tags: list[str] = Field(default_factory=list)


class AgentResult(BaseModel):
    agent_name: str
    success: bool
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    duration_ms: int = 0
    tool_calls_made: int = 0


class Decision(BaseModel):
    action: str  # rollback|escalate|notify|monitor|no_action
    confidence: float
    rationale: str
    requires_human_approval: bool = False
    approved: bool | None = None
    approver: str | None = None


class NexusWorkflowState(BaseModel):
    """
    Central state for the LangGraph StateGraph.
    All nodes read from and write to this object.
    """

    # Identity
    workflow_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    trace_id: str = Field(default_factory=lambda: str(uuid.uuid4()))

    # Incoming event
    source: str = ""
    raw_payload: dict[str, Any] = Field(default_factory=dict)
    event_id: str = ""
    received_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

    # Classification
    classification: EventClassification | None = None

    # Agent orchestration
    planned_agents: list[str] = Field(default_factory=list)
    dispatched_agents: list[str] = Field(default_factory=list)
    agent_results: dict[str, AgentResult] = Field(default_factory=dict)

    # Synthesis
    correlated_evidence: dict[str, Any] = Field(default_factory=dict)
    rca_summary: str = ""
    confidence: float = 0.0

    # Decision
    decision: Decision | None = None

    # Execution
    actions_taken: list[str] = Field(default_factory=list)
    rollback_attempted: bool = False
    rollback_succeeded: bool | None = None

    # Communications
    slack_message_ts: str | None = None
    jira_ticket_id: str | None = None
    pagerduty_incident_id: str | None = None

    # Recovery
    retry_count: int = 0
    max_retries: int = 3
    last_error: str | None = None
    recovery_attempted: bool = False

    # Postmortem
    postmortem_generated: bool = False
    postmortem_url: str | None = None

    # Flow control
    current_node: str = ""
    next_node: str | None = None
    is_complete: bool = False
    is_failed: bool = False
    needs_recovery: bool = False

    # Streaming / UI updates
    log_entries: list[str] = Field(default_factory=list)
    timeline: list[dict[str, Any]] = Field(default_factory=list)

    def add_log(self, message: str) -> None:
        ts = datetime.utcnow().isoformat()
        self.log_entries.append(f"[{ts}] {message}")

    def add_timeline_event(self, event: str, data: dict[str, Any] | None = None) -> None:
        self.timeline.append({
            "timestamp": datetime.utcnow().isoformat(),
            "event": event,
            "data": data or {},
        })

    def record_agent_result(self, result: AgentResult) -> None:
        self.agent_results[result.agent_name] = result
        if result.agent_name in self.dispatched_agents:
            self.add_timeline_event(
                f"agent_completed:{result.agent_name}",
                {"success": result.success, "duration_ms": result.duration_ms},
            )
