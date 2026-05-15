"""
NEXUS — Workflow Planner
Determines which agents to dispatch based on event classification.
"""
from app.orchestration.state_graph import EventClassification
from app.observability.logging import get_logger

logger = get_logger(__name__)

# Agent selection rules indexed by event type
AGENT_MAP: dict[str, list[str]] = {
    "deployment_failure":   ["metrics_agent", "error_agent", "deploy_agent", "runbook_agent"],
    "service_degradation":  ["metrics_agent", "error_agent", "runbook_agent"],
    "error_spike":          ["error_agent", "metrics_agent", "runbook_agent"],
    "infrastructure":       ["metrics_agent", "deploy_agent", "runbook_agent"],
    "security":             ["error_agent", "runbook_agent"],
    "unknown":              ["metrics_agent", "error_agent"],
}

SEVERITY_EXTRAS: dict[str, list[str]] = {
    "P1": ["synthesis_agent", "communications_agent", "postmortem_agent"],
    "P2": ["synthesis_agent", "communications_agent"],
    "P3": ["synthesis_agent"],
    "P4": [],
}


class WorkflowPlanner:
    def plan(self, classification: EventClassification | None) -> list[str]:
        if not classification:
            return ["metrics_agent", "error_agent"]

        base = AGENT_MAP.get(classification.event_type, AGENT_MAP["unknown"])
        extras = SEVERITY_EXTRAS.get(classification.severity, [])

        # Deduplicate while preserving order
        seen: set[str] = set()
        agents: list[str] = []
        for agent in base + extras:
            if agent not in seen:
                agents.append(agent)
                seen.add(agent)

        logger.info(
            "Planned agents",
            event_type=classification.event_type,
            severity=classification.severity,
            agents=agents,
        )
        return agents
