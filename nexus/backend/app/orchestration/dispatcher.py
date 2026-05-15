"""
NEXUS — Agent Dispatcher
Runs all planned agents concurrently using asyncio.gather with
per-agent timeout and error isolation.
"""
import asyncio
import importlib
import time
from typing import TYPE_CHECKING

from app.observability.logging import get_logger
from app.observability.tracing import start_span
from app.orchestration.state_graph import AgentResult

if TYPE_CHECKING:
    from app.orchestration.state_graph import NexusWorkflowState

logger = get_logger(__name__)

# Registry: agent_name -> (module, class)
AGENT_REGISTRY: dict[str, tuple[str, str]] = {
    "metrics_agent":        ("app.agents.metrics_agent.agent", "MetricsAgent"),
    "error_agent":          ("app.agents.error_agent.agent", "ErrorAgent"),
    "deploy_agent":         ("app.agents.deploy_agent.agent", "DeployAgent"),
    "runbook_agent":        ("app.agents.runbook_agent.agent", "RunbookAgent"),
    "synthesis_agent":      ("app.agents.synthesis_agent.agent", "SynthesisAgent"),
    "communications_agent": ("app.agents.communications_agent.agent", "CommunicationsAgent"),
    "postmortem_agent":     ("app.agents.postmortem_agent.agent", "PostmortemAgent"),
}


async def _run_agent(
    agent_name: str,
    state: "NexusWorkflowState",
    timeout: int = 120,
) -> AgentResult:
    """Import and execute a single agent with timeout and error isolation."""
    start = time.monotonic()
    with start_span(f"dispatch.{agent_name}", {"agent": agent_name, "workflow_id": state.workflow_id}):
        try:
            module_path, class_name = AGENT_REGISTRY[agent_name]
            module = importlib.import_module(module_path)
            agent_cls = getattr(module, class_name)
            agent = agent_cls()

            result = await asyncio.wait_for(agent.run(state), timeout=timeout)
            duration = int((time.monotonic() - start) * 1000)
            result.duration_ms = duration
            logger.info("Agent completed", agent=agent_name, duration_ms=duration)
            return result

        except asyncio.TimeoutError:
            duration = int((time.monotonic() - start) * 1000)
            logger.error("Agent timed out", agent=agent_name, timeout=timeout)
            return AgentResult(
                agent_name=agent_name,
                success=False,
                error=f"Agent timed out after {timeout}s",
                duration_ms=duration,
            )
        except Exception as exc:
            duration = int((time.monotonic() - start) * 1000)
            logger.error("Agent failed", agent=agent_name, error=str(exc))
            return AgentResult(
                agent_name=agent_name,
                success=False,
                error=str(exc),
                duration_ms=duration,
            )


class AgentDispatcher:
    async def dispatch_all(
        self,
        agents: list[str],
        workflow_state: "NexusWorkflowState",
    ) -> list[AgentResult]:
        """Dispatch all agents concurrently, return all results."""
        from app.config.settings import get_settings
        timeout = get_settings().agent_timeout

        logger.info("Dispatching agents", count=len(agents), agents=agents)

        tasks = [
            _run_agent(agent_name, workflow_state, timeout)
            for agent_name in agents
            if agent_name in AGENT_REGISTRY
        ]

        results = await asyncio.gather(*tasks, return_exceptions=False)
        return list(results)
