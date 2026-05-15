"""
NEXUS — Communications Agent
Posts real Slack updates, creates Jira tickets, and notifies PagerDuty.
"""
import json
from typing import Any

from app.agents.base import BaseAgent
from app.observability.tracing import trace_agent
from app.orchestration.state_graph import AgentResult
from app.observability.logging import get_logger

logger = get_logger(__name__)


class CommunicationsAgent(BaseAgent):
    name = "communications_agent"
    description = "Sends Slack notifications, creates Jira tickets, and PagerDuty updates."

    @trace_agent("communications_agent")
    async def run(self, state: Any) -> AgentResult:
        from app.tools.slack_tools import post_incident_message, update_incident_message
        from app.tools.jira_tools import create_incident_ticket

        results: dict[str, Any] = {}
        severity = state.classification.severity if state.classification else "P3"
        service = state.classification.affected_service if state.classification else "unknown"

        try:
            # Build Slack message
            slack_text = self._build_slack_message(state, severity, service)

            # Post to Slack
            try:
                slack_result = await self._call_tool(
                    post_incident_message,
                    slack_text,
                    severity=severity,
                    workflow_id=state.workflow_id,
                )
                results["slack_ts"] = slack_result.get("ts")
                results["slack_channel"] = slack_result.get("channel")
            except Exception as e:
                logger.warning("Slack notification failed", error=str(e))

            # Create Jira ticket for P1/P2
            if severity in ("P1", "P2"):
                try:
                    jira_result = await self._call_tool(
                        create_incident_ticket,
                        title=f"[{severity}] {service} - {state.classification.event_type if state.classification else 'Incident'}",
                        description=state.rca_summary,
                        severity=severity,
                        workflow_id=state.workflow_id,
                    )
                    results["jira_id"] = jira_result.get("key")
                    results["jira_url"] = jira_result.get("url")
                except Exception as e:
                    logger.warning("Jira ticket creation failed", error=str(e))

            return self._ok(results)

        except Exception as exc:
            return self._fail(str(exc), results)

    def _build_slack_message(self, state: Any, severity: str, service: str) -> str:
        action = state.decision.action if state.decision else "monitoring"
        confidence_pct = f"{state.confidence:.0%}"

        return (
            f":rotating_light: *NEXUS Incident — {severity}*\n"
            f"*Service:* `{service}`\n"
            f"*Action:* `{action}`\n"
            f"*Confidence:* {confidence_pct}\n"
            f"*RCA:* {state.rca_summary[:500] if state.rca_summary else 'Analysis in progress...'}\n"
            f"*Workflow:* `{state.workflow_id}`"
        )
