"""
NEXUS — Postmortem Agent
Generates structured postmortem docs in Jira/Notion and stores in episodic memory.
"""
import json
from typing import Any

from app.agents.base import BaseAgent
from app.observability.tracing import trace_agent
from app.orchestration.state_graph import AgentResult
from app.observability.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a postmortem writer for the NEXUS SRE platform.

Generate a structured 5-Why postmortem document. Use the incident data and RCA provided.

Output markdown with sections:
## Summary
## Timeline
## Root Cause
## Contributing Factors
## Impact
## What Went Well
## What Went Wrong
## Action Items
## 5-Whys Analysis
"""


class PostmortemAgent(BaseAgent):
    name = "postmortem_agent"
    description = "Generates structured postmortem documents and stores incident learnings."

    @trace_agent("postmortem_agent")
    async def run(self, state: Any) -> AgentResult:
        from app.tools.jira_tools import create_postmortem_page

        try:
            messages = [{
                "role": "user",
                "content": (
                    f"Incident ID: {state.workflow_id}\n"
                    f"Service: {state.classification.affected_service if state.classification else 'unknown'}\n"
                    f"Severity: {state.classification.severity if state.classification else 'P3'}\n"
                    f"RCA: {state.rca_summary}\n"
                    f"Actions taken: {state.actions_taken}\n"
                    f"Timeline: {json.dumps(state.timeline[-20:], indent=2)}\n\n"
                    "Write the full postmortem document."
                ),
            }]

            response = await self._complete(SYSTEM_PROMPT, messages, max_tokens=4096)
            postmortem_md = response.content[0].text if response.content else ""

            # Create Jira/Confluence page
            try:
                jira_result = await self._call_tool(
                    create_postmortem_page,
                    title=f"Postmortem: {state.workflow_id}",
                    content=postmortem_md,
                    workflow_id=state.workflow_id,
                )
                url = jira_result.get("url", "")
            except Exception as e:
                logger.warning("Failed to create postmortem page", error=str(e))
                url = ""

            # Store in episodic memory
            from app.memory.episodic_memory import store_incident
            await store_incident(state)

            return self._ok({"url": url, "postmortem_md": postmortem_md})

        except Exception as exc:
            return self._fail(str(exc))
