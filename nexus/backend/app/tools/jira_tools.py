"""
NEXUS — Jira Tools
Real Jira API integration for ticket and postmortem page creation.
"""
from typing import Any

import httpx

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.observability.tracing import trace_tool

settings = get_settings()
logger = get_logger(__name__)


def _jira_auth() -> tuple[str, str]:
    return (settings.jira.email, settings.jira.api_token.get_secret_value())


@trace_tool("jira_create_ticket")
async def create_incident_ticket(
    title: str,
    description: str,
    severity: str = "P3",
    workflow_id: str = "",
) -> dict[str, Any]:
    """Create a Jira incident ticket."""
    priority_map = {"P1": "Highest", "P2": "High", "P3": "Medium", "P4": "Low"}
    priority = priority_map.get(severity, "Medium")

    payload = {
        "fields": {
            "project": {"key": settings.jira.project_key},
            "summary": title,
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": description[:3000]}],
                    }
                ],
            },
            "issuetype": {"name": "Incident"},
            "priority": {"name": priority},
            "labels": ["nexus", f"workflow-{workflow_id[:8]}"],
        }
    }

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{settings.jira.server}/rest/api/3/issue",
            auth=_jira_auth(),
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            "key": data.get("key"),
            "id": data.get("id"),
            "url": f"{settings.jira.server}/browse/{data.get('key')}",
        }


@trace_tool("jira_create_postmortem")
async def create_postmortem_page(
    title: str,
    content: str,
    workflow_id: str = "",
) -> dict[str, Any]:
    """Create a postmortem Jira page (Confluence-style)."""
    payload = {
        "fields": {
            "project": {"key": settings.jira.project_key},
            "summary": title,
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": content[:5000]}],
                    }
                ],
            },
            "issuetype": {"name": "Postmortem"},
            "labels": ["nexus-postmortem", f"workflow-{workflow_id[:8]}"],
        }
    }

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{settings.jira.server}/rest/api/3/issue",
            auth=_jira_auth(),
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            "key": data.get("key"),
            "url": f"{settings.jira.server}/browse/{data.get('key')}",
        }
