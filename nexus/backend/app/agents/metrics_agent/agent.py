"""
NEXUS — Metrics Agent
Queries Datadog, Prometheus, and CloudWatch for anomaly signals.
"""
from typing import Any

from app.agents.base import BaseAgent
from app.observability.logging import get_logger
from app.observability.tracing import trace_agent
from app.orchestration.state_graph import AgentResult

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a senior SRE metrics analyst for the NEXUS platform.

Your job is to analyze operational metrics data from monitoring systems (Datadog, 
Prometheus, CloudWatch) to identify anomalies, patterns, and root causes.

Given raw metrics data, you MUST:
1. Identify key metric anomalies (CPU, memory, latency, error rate, throughput)
2. Correlate metrics with the reported incident timeline
3. Identify the probable root cause metric
4. Score confidence (0.0 - 1.0) in your findings
5. Recommend whether further investigation is needed

Output JSON with structure:
{
  "anomalies": [...],
  "root_cause_metric": "...",
  "confidence": 0.0,
  "timeline_correlation": "...",
  "recommendation": "..."
}
"""


class MetricsAgent(BaseAgent):
    name = "metrics_agent"
    description = "Analyzes operational metrics to identify anomalies and patterns."

    @trace_agent("metrics_agent")
    async def run(self, state: Any) -> AgentResult:
        from app.tools.datadog_tools import get_metrics_snapshot, get_service_monitors
        from app.tools.kubernetes_tools import get_pod_metrics

        workflow_id = state.workflow_id
        classification = state.classification

        try:
            service = classification.affected_service if classification else "unknown"
            logger.info("MetricsAgent starting", workflow_id=workflow_id, service=service)

            # Gather metrics concurrently
            import asyncio
            dd_metrics, dd_monitors, k8s_metrics = await asyncio.gather(
                self._call_tool(get_metrics_snapshot, service, workflow_id=workflow_id),
                self._call_tool(get_service_monitors, service, workflow_id=workflow_id),
                self._call_tool(get_pod_metrics, service, workflow_id=workflow_id),
                return_exceptions=True,
            )

            metrics_data = {
                "datadog_metrics": dd_metrics if not isinstance(dd_metrics, Exception) else {},
                "datadog_monitors": dd_monitors if not isinstance(dd_monitors, Exception) else {},
                "kubernetes_metrics": k8s_metrics if not isinstance(k8s_metrics, Exception) else {},
            }

            # Query similar past incidents for context
            similar = await self._get_similar_incidents(
                query=f"{service} metrics anomaly {classification.event_type if classification else ''}",
                limit=3,
            )

            messages = [
                {
                    "role": "user",
                    "content": (
                        f"Incident: {state.raw_payload}\n\n"
                        f"Service: {service}\n\n"
                        f"Metrics Data:\n{metrics_data}\n\n"
                        f"Similar past incidents:\n{similar}\n\n"
                        "Analyze the metrics and return a JSON response."
                    ),
                }
            ]

            response = await self._complete(
                system=SYSTEM_PROMPT,
                messages=messages,
                max_tokens=2048,
            )

            analysis_text = response.content[0].text if response.content else "{}"

            return self._ok({
                "analysis": analysis_text,
                "raw_metrics": metrics_data,
                "similar_incidents": similar,
            })

        except Exception as exc:
            return self._fail(str(exc))
