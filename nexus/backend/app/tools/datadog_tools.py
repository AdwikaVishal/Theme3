"""
NEXUS — Datadog Tools
Real API integration using the Datadog API client.
"""
import os
from typing import Any

import httpx

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.observability.tracing import trace_tool

settings = get_settings()
logger = get_logger(__name__)

DD_BASE = f"https://api.{settings.datadog.site}"


def _dd_headers() -> dict[str, str]:
    return {
        "DD-API-KEY": settings.datadog.api_key.get_secret_value(),
        "DD-APPLICATION-KEY": settings.datadog.app_key.get_secret_value(),
        "Content-Type": "application/json",
    }


@trace_tool("datadog_get_metrics")
async def get_metrics_snapshot(service: str, window_minutes: int = 60) -> dict[str, Any]:
    """Fetch key metrics for a service from Datadog."""
    now = int(__import__("time").time())
    start = now - (window_minutes * 60)

    queries = {
        "error_rate": f"sum:trace.servlet.request.errors{{service:{service}}}.as_rate()",
        "latency_p99": f"p99:trace.servlet.request.duration{{service:{service}}}",
        "throughput": f"sum:trace.servlet.request.hits{{service:{service}}}.as_rate()",
        "cpu": f"avg:kubernetes.cpu.usage.total{{kube_deployment:{service}}}",
        "memory": f"avg:kubernetes.memory.usage{{kube_deployment:{service}}}",
    }

    results: dict[str, Any] = {}
    async with httpx.AsyncClient(timeout=30) as client:
        for metric_name, query in queries.items():
            try:
                resp = await client.get(
                    f"{DD_BASE}/api/v1/query",
                    headers=_dd_headers(),
                    params={"from": start, "to": now, "query": query},
                )
                resp.raise_for_status()
                data = resp.json()
                series = data.get("series", [])
                if series:
                    pointlist = series[0].get("pointlist", [])
                    results[metric_name] = {
                        "latest": pointlist[-1][1] if pointlist else None,
                        "series": pointlist[-10:],  # last 10 points
                    }
            except Exception as e:
                logger.warning(f"Datadog metric query failed: {metric_name}", error=str(e))
                results[metric_name] = {"error": str(e)}

    return results


@trace_tool("datadog_get_monitors")
async def get_service_monitors(service: str) -> list[dict[str, Any]]:
    """Get all triggered monitors for a service."""
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.get(
                f"{DD_BASE}/api/v1/monitor",
                headers=_dd_headers(),
                params={
                    "monitor_tags": f"service:{service}",
                    "with_downtimes": False,
                },
            )
            resp.raise_for_status()
            monitors = resp.json()
            # Filter to only triggered/alerting monitors
            return [
                m for m in monitors
                if m.get("overall_state") in ("Alert", "Warn", "No Data")
            ]
        except Exception as e:
            logger.warning("Failed to fetch Datadog monitors", error=str(e))
            return []
