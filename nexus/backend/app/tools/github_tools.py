"""
NEXUS — GitHub Tools
Real GitHub API integration for commit history, deployments, and rollback triggers.
"""
from typing import Any

import httpx

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.observability.tracing import trace_tool

settings = get_settings()
logger = get_logger(__name__)

GH_BASE = "https://api.github.com"


def _gh_headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.github.token.get_secret_value()}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


@trace_tool("github_get_commits")
async def get_recent_commits(service: str, hours: int = 24) -> list[dict[str, Any]]:
    """Get commits from the last N hours for a repository."""
    import arrow
    since = arrow.utcnow().shift(hours=-hours).isoformat()

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.get(
                f"{GH_BASE}/repos/{settings.github.app_id}/{service}/commits",
                headers=_gh_headers(),
                params={"since": since, "per_page": 30},
            )
            resp.raise_for_status()
            commits = resp.json()
            return [
                {
                    "sha": c["sha"][:8],
                    "full_sha": c["sha"],
                    "message": c["commit"]["message"][:200],
                    "author": c["commit"]["author"]["name"],
                    "timestamp": c["commit"]["author"]["date"],
                    "url": c["html_url"],
                }
                for c in commits
            ]
        except Exception as e:
            logger.warning("GitHub commits fetch failed", error=str(e))
            return []


@trace_tool("github_deployment_status")
async def get_deployment_status(service: str) -> list[dict[str, Any]]:
    """Get recent GitHub deployment statuses."""
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            resp = await client.get(
                f"{GH_BASE}/repos/{settings.github.app_id}/{service}/deployments",
                headers=_gh_headers(),
                params={"per_page": 5},
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.warning("GitHub deployments fetch failed", error=str(e))
            return []


@trace_tool("github_trigger_rollback")
async def trigger_rollback_workflow(
    service: str, sha: str | None = None
) -> dict[str, Any]:
    """Trigger a GitHub Actions rollback workflow."""
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            payload: dict[str, Any] = {
                "ref": "main",
                "inputs": {"sha": sha or "HEAD~1", "service": service},
            }
            resp = await client.post(
                f"{GH_BASE}/repos/{settings.github.app_id}/{service}/actions/workflows/rollback.yml/dispatches",
                headers=_gh_headers(),
                json=payload,
            )
            resp.raise_for_status()
            return {"triggered": True, "sha": sha}
        except Exception as e:
            logger.warning("GitHub rollback trigger failed", error=str(e))
            return {"triggered": False, "error": str(e)}
