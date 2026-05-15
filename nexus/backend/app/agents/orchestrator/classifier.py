"""
NEXUS — Event Classifier
Classifies incoming operational events into actionable categories.
"""
import json
from app.agents.base import BaseAgent
from app.orchestration.state_graph import EventClassification

SYSTEM_PROMPT = """You are a senior SRE event classifier.
Given an incident payload from PagerDuty, GitHub, or Datadog, classify it into:
- event_type: deployment_failure | service_degradation | error_spike | infrastructure | security | unknown
- severity: P1 | P2 | P3 | P4
- affected_service: string
- confidence: 0.0 to 1.0

Output JSON only.
"""

class EventClassifier(BaseAgent):
    name = "classifier"

    async def classify(self, payload: dict, source: str) -> EventClassification:
        messages = [
            {"role": "user", "content": f"Source: {source}\nPayload: {json.dumps(payload)}"}
        ]
        response = await self._complete(SYSTEM_PROMPT, messages)
        raw_text = response.content[0].text if response.content else "{}"
        try:
            data = json.loads(raw_text)
        except:
            # Fallback parsing
            import re
            match = re.search(r"\{.*\}", raw_text, re.DOTALL)
            data = json.loads(match.group()) if match else {}
        
        return EventClassification(**data)
