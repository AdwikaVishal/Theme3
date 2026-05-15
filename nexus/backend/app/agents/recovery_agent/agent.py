"""
NEXUS — Recovery Agent
Executes remediation: rollbacks, pod restarts, scaling actions.
"""
from typing import Any

from app.agents.base import BaseAgent
from app.observability.tracing import trace_agent
from app.orchestration.state_graph import AgentResult
from app.observability.logging import get_logger

logger = get_logger(__name__)


class RecoveryAgent(BaseAgent):
    name = "recovery_agent"
    description = "Executes rollbacks, pod restarts, and automated remediation."

    @trace_agent("recovery_agent")
    async def run(self, state: Any) -> AgentResult:
        return self._ok({"status": "monitoring"})

    async def execute_rollback(self, state: Any) -> AgentResult:
        from app.tools.kubernetes_tools import rollback_deployment
        from app.tools.github_tools import trigger_rollback_workflow
        import asyncio, json

        service = state.classification.affected_service if state.classification else "unknown"
        rollback_sha = None
        deploy_result = state.agent_results.get("deploy_agent")
        if deploy_result and deploy_result.success:
            try:
                parsed = json.loads(deploy_result.data.get("analysis", "{}"))
                rollback_sha = parsed.get("rollback_target_sha")
            except Exception:
                pass

        try:
            k8s_result, gh_result = await asyncio.gather(
                self._call_tool(rollback_deployment, service, workflow_id=state.workflow_id),
                self._call_tool(trigger_rollback_workflow, service, sha=rollback_sha, workflow_id=state.workflow_id),
                return_exceptions=True,
            )
            return self._ok({
                "rollback_executed": True,
                "k8s": str(k8s_result),
                "github": str(gh_result),
            })
        except Exception as exc:
            return self._fail(str(exc))
