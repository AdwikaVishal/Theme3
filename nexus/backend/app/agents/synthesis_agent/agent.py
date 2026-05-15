"""
NEXUS — Synthesis Agent
Correlates all agent results into a unified RCA with confidence score.
"""
import json
from typing import Any

from app.agents.base import BaseAgent
from app.observability.tracing import trace_agent
from app.orchestration.state_graph import AgentResult
from app.observability.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a principal SRE synthesizer for the NEXUS platform.

You receive outputs from specialized analysis agents and must:
1. Correlate and cross-validate the evidence
2. Build a unified root cause analysis (RCA)
3. Calculate an overall confidence score (0.0 - 1.0)
4. Recommend a specific action: rollback | escalate | notify | monitor | no_action
5. Explain your reasoning step by step

Output JSON:
{
  "rca_summary": "...",
  "root_cause": "...",
  "evidence": {
    "metrics": "...",
    "errors": "...",
    "deployment": "..."
  },
  "confidence": 0.0,
  "recommended_action": "rollback|escalate|notify|monitor|no_action",
  "action_rationale": "...",
  "risk_level": "high|medium|low"
}
"""


class SynthesisAgent(BaseAgent):
    name = "synthesis_agent"
    description = "Synthesizes all agent outputs into a unified RCA with confidence score."

    @trace_agent("synthesis_agent")
    async def run(self, state: Any) -> AgentResult:
        try:
            # Gather all agent analyses
            evidence: dict[str, Any] = {}
            for agent_name, result in state.agent_results.items():
                if result.success and result.data:
                    evidence[agent_name] = result.data.get("analysis", "No data")

            similar = await self._get_similar_incidents(
                query=state.rca_summary or str(state.raw_payload)[:200],
                limit=5,
            )

            messages = [{
                "role": "user",
                "content": (
                    f"Incident: {json.dumps(state.raw_payload, indent=2)}\n\n"
                    f"Classification: {state.classification.model_dump() if state.classification else {}}\n\n"
                    f"Agent Evidence:\n{json.dumps(evidence, indent=2)}\n\n"
                    f"Similar past incidents:\n{json.dumps(similar, indent=2)}\n\n"
                    "Synthesize into a full RCA and return JSON."
                ),
            }]

            response = await self._complete(
                system=SYSTEM_PROMPT,
                messages=messages,
                max_tokens=4096,
            )

            raw_text = response.content[0].text if response.content else "{}"

            # Parse the JSON response
            try:
                parsed = json.loads(raw_text)
            except json.JSONDecodeError:
                # Extract JSON from text
                import re
                match = re.search(r"\{.*\}", raw_text, re.DOTALL)
                parsed = json.loads(match.group()) if match else {}

            confidence = float(parsed.get("confidence", 0.5))
            rca_summary = parsed.get("rca_summary", raw_text)

            return self._ok({
                "rca_summary": rca_summary,
                "confidence": confidence,
                "evidence": parsed.get("evidence", {}),
                "recommended_action": parsed.get("recommended_action", "monitor"),
                "risk_level": parsed.get("risk_level", "medium"),
                "full_synthesis": parsed,
            })

        except Exception as exc:
            return self._fail(str(exc))
