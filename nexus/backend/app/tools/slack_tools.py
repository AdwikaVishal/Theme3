"""
NEXUS — Slack Tools
Real Slack SDK integration for incident notifications.
"""
from typing import Any

from slack_sdk.web.async_client import AsyncWebClient

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.observability.tracing import trace_tool

settings = get_settings()
logger = get_logger(__name__)

SEVERITY_COLORS = {
    "P1": "#FF0000",
    "P2": "#FF6600",
    "P3": "#FFCC00",
    "P4": "#36A64F",
}


def _client() -> AsyncWebClient:
    return AsyncWebClient(token=settings.slack.bot_token.get_secret_value())


@trace_tool("slack_post_incident")
async def post_incident_message(
    text: str,
    severity: str = "P3",
    channel: str | None = None,
) -> dict[str, Any]:
    """Post a formatted incident message to Slack."""
    target = channel or settings.slack.ops_channel
    color = SEVERITY_COLORS.get(severity, "#888888")

    client = _client()
    try:
        resp = await client.chat_postMessage(
            channel=target,
            text=text,
            attachments=[
                {
                    "color": color,
                    "text": text,
                    "footer": "NEXUS Autonomous SRE",
                    "ts": str(__import__("time").time()),
                }
            ],
        )
        return {"ts": resp["ts"], "channel": resp["channel"]}
    except Exception as e:
        logger.error("Slack post failed", error=str(e))
        raise


@trace_tool("slack_update_incident")
async def update_incident_message(
    channel: str, ts: str, text: str
) -> dict[str, Any]:
    """Update an existing Slack incident thread."""
    client = _client()
    try:
        resp = await client.chat_update(channel=channel, ts=ts, text=text)
        return {"ts": resp["ts"], "channel": resp["channel"]}
    except Exception as e:
        logger.error("Slack update failed", error=str(e))
        raise
