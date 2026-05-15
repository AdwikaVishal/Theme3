"""
NEXUS — Decision Engine
Decides on the final remediation action based on agent evidence and confidence.
"""
from app.agents.base import BaseAgent
from app.orchestration.state_graph import NexusWorkflowState, Decision

SYSTEM_PROMPT = """You are a principal SRE decision engine.
Analyze the synthesized RCA and agent evidence to decide on the next action.
Actions: rollback | escalate | notify | monitor | no_action

Output JSON:
{
  "action": "...",
  "confidence": 0.0,
  "rationale": "...",
  "requires_human_approval": bool
}
"""

class DecisionEngine(BaseAgent):
    name = "decision_engine"

    async def decide(self, state: NexusWorkflowState) -> Decision:
        messages = [
            {"role": "user", "content": f"RCA: {state.rca_summary}\nEvidence: {state.correlated_evidence}"}
        ]
        response = await self._complete(SYSTEM_PROMPT, messages)
        import json
        raw_text = response.content[0].text if response.content else "{}"
        try:
            data = json.loads(raw_text)
        except:
            import re
            match = re.search(r"\{.*\}", raw_text, re.DOTALL)
            data = json.loads(match.group()) if match else {}
        
        return Decision(**data)
