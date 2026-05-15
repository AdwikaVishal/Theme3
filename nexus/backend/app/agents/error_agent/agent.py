"""
NEXUS — Error Agent
Queries Sentry for error traces, stack traces, and error rate spikes.
"""
from typing import Any

from app.agents.base import BaseAgent
from app.observability.tracing import trace_agent
from app.orchestration.state_graph import AgentResult
from app.observability.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a senior error analysis engineer for the NEXUS platform.

Analyze error data from Sentry and error tracking systems to:
1. Identify the root error causing the incident
2. Trace the error propagation path
3. Find the first occurrence and impact scope
4. Check for recent regressions or new error patterns
5. Rate confidence (0.0 - 1.0) in your diagnosis

Output JSON:
{
  "root_error": "...",
  "error_chain": [...],
  "first_seen": "...",
  "affected_users": 0,
  "regression": true/false,
  "confidence": 0.0,
  "stack_trace_summary": "..."
}
"""


class ErrorAgent(BaseAgent):
    name = "error_agent"
    description = "Analyzes Sentry errors, stack traces, and error rate patterns."

    @trace_agent("error_agent")
    async def run(self, state: Any) -> AgentResult:
        from app.tools.sentry_tools import get_latest_issues, get_error_rate_trend

        workflow_id = state.workflow_id
        service = state.classification.affected_service if state.classification else "unknown"

        try:
            import asyncio
            issues, trend = await asyncio.gather(
                self._call_tool(get_latest_issues, service, workflow_id=workflow_id),
                self._call_tool(get_error_rate_trend, service, workflow_id=workflow_id),
                return_exceptions=True,
            )

            error_data = {
                "sentry_issues": issues if not isinstance(issues, Exception) else [],
                "error_trend": trend if not isinstance(trend, Exception) else {},
            }

            messages = [
                {
                    "role": "user",
                    "content": (
                        f"Service: {service}\nIncident payload: {state.raw_payload}\n\n"
                        f"Error data:\n{error_data}\n\n"
                        "Diagnose the root error and return JSON."
                    ),
                }
            ]

            response = await self._complete(SYSTEM_PROMPT, messages)
            return self._ok({
                "analysis": response.content[0].text if response.content else "{}",
                "raw_errors": error_data,
            })

        except Exception as exc:
            return self._fail(str(exc))
