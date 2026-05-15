"""
NEXUS — Runbook Agent
Retrieves and analyzes runbooks for the affected service.
"""
from typing import Any
from app.agents.base import BaseAgent
from app.orchestration.state_graph import AgentResult

class RunbookAgent(BaseAgent):
    name = "runbook_agent"

    async def run(self, state: Any) -> AgentResult:
        service = state.classification.affected_service if state.classification else "unknown"
        # Search semantic memory for runbooks
        from app.memory.semantic_memory import search_similar_incidents
        runbooks = await search_similar_incidents(f"runbook for {service}", limit=2)
        
        return self._ok({
            "analysis": f"Suggested runbook steps based on {len(runbooks)} matching docs.",
            "runbooks": runbooks
        })
