"""
NEXUS — Sentry Tools
Real Sentry API integration for error tracking.
"""
from typing import Any

import httpx

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.observability.tracing import trace_tool

settings = get_settings()
logger = get_logger(__name__)

SENTRY_BASE = "https://sentry.io/api/0"


def _sentry_headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.sentry.auth_token.get_secret_value()}",
        "Content-Type": "application/json",
    }


@trace_tool("sentry_get_issues")
async def get_latest_issues(service: str, limit: int = 10) -> list[dict[str, Any]]:
    """Get latest issues from Sentry for a project/service."""
    org = settings.sentry.org
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.get(
                f"{SENTRY_BASE}/projects/{org}/{service}/issues/",
                headers=_sentry_headers(),
                params={
                    "query": "is:unresolved",
                    "sort": "date",
                    "limit": limit,
                },
            )
            resp.raise_for_status()
            issues = resp.json()
            return [
                {
                    "id": i.get("id"),
                    "title": i.get("title"),
                    "level": i.get("level"),
                    "count": i.get("count"),
                    "firstSeen": i.get("firstSeen"),
                    "lastSeen": i.get("lastSeen"),
                    "culprit": i.get("culprit"),
                    "permalink": i.get("permalink"),
                }
                for i in issues
            ]
        except Exception as e:
            logger.warning("Sentry issues fetch failed", error=str(e))
            return []


@trace_tool("sentry_error_trend")
async def get_error_rate_trend(service: str) -> dict[str, Any]:
    """Get 24-hour error rate trend for a service."""
    org = settings.sentry.org
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.get(
                f"{SENTRY_BASE}/organizations/{org}/stats_v2/",
                headers=_sentry_headers(),
                params={
                    "project": service,
                    "category": "error",
                    "interval": "1h",
                    "statsPeriod": "24h",
                    "field": ["sum(quantity)"],
                },
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.warning("Sentry trend fetch failed", error=str(e))
            return {}
