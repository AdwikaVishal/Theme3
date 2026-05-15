"""
NEXUS — Deploy Agent
Queries GitHub and ArgoCD for recent deployment context.
"""
from typing import Any

from app.agents.base import BaseAgent
from app.observability.tracing import trace_agent
from app.orchestration.state_graph import AgentResult
from app.observability.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a deployment forensics engineer for the NEXUS platform.

Analyze recent deployment history to determine if a deployment caused the incident:
1. List recent deployments (last 24h) for the affected service
2. Identify suspicious commits (config changes, dependency bumps, major refactors)
3. Determine if rollback is safe and to which version
4. Score confidence (0.0 - 1.0) that a deployment caused the incident

Output JSON:
{
  "recent_deployments": [...],
  "suspected_deployment": {...},
  "rollback_safe": true/false,
  "rollback_target_sha": "...",
  "confidence": 0.0,
  "reasoning": "..."
}
"""


class DeployAgent(BaseAgent):
    name = "deploy_agent"
    description = "Analyzes deployment history to correlate deployments with incidents."

    @trace_agent("deploy_agent")
    async def run(self, state: Any) -> AgentResult:
        from app.tools.github_tools import get_recent_commits, get_deployment_status

        service = state.classification.affected_service if state.classification else "unknown"
        workflow_id = state.workflow_id

        try:
            import asyncio
            commits, deployments = await asyncio.gather(
                self._call_tool(get_recent_commits, service, hours=24, workflow_id=workflow_id),
                self._call_tool(get_deployment_status, service, workflow_id=workflow_id),
                return_exceptions=True,
            )

            deploy_data = {
                "commits": commits if not isinstance(commits, Exception) else [],
                "deployments": deployments if not isinstance(deployments, Exception) else [],
            }

            messages = [{
                "role": "user",
                "content": (
                    f"Service: {service}\nIncident: {state.raw_payload}\n\n"
                    f"Deployment data:\n{deploy_data}\n\n"
                    "Analyze and return JSON."
                ),
            }]

            response = await self._complete(SYSTEM_PROMPT, messages)
            return self._ok({
                "analysis": response.content[0].text if response.content else "{}",
                "raw_deploy_data": deploy_data,
            })

        except Exception as exc:
            return self._fail(str(exc))
