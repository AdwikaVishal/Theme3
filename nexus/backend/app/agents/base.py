"""
NEXUS — Base Agent
Abstract base class all specialized agents inherit from.
Provides: LLM client, tool execution, memory access, retry, tracing, structured output.
"""
import time
from abc import ABC, abstractmethod
from typing import Any

import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.observability.tracing import start_span
from app.orchestration.state_graph import AgentResult

settings = get_settings()
logger = get_logger(__name__)


class BaseAgent(ABC):
    """Abstract base for all NEXUS agents."""

    name: str = "base_agent"
    description: str = ""

    def __init__(self) -> None:
        self._client = anthropic.AsyncAnthropic(
            api_key=settings.anthropic.api_key.get_secret_value()
        )
        self._model = settings.anthropic.model
        self._tool_calls_made = 0

    # ─── Core Interface ───────────────────────────────────────────────────────

    @abstractmethod
    async def run(self, state: Any) -> AgentResult:
        """Execute the agent and return a structured result."""
        ...

    # ─── LLM Completion ───────────────────────────────────────────────────────

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    )
    async def _complete(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int | None = None,
    ) -> anthropic.types.Message:
        """Call the Anthropic Claude API with retry logic."""
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens or settings.anthropic.max_tokens,
            "system": system,
            "messages": messages,
        }
        if tools:
            kwargs["tools"] = tools

        with start_span(f"llm.{self.name}", {"model": self._model, "agent": self.name}):
            response = await self._client.messages.create(**kwargs)

        return response

    # ─── Tool Execution ───────────────────────────────────────────────────────

    async def _call_tool(
        self,
        tool_func,
        *args,
        workflow_id: str = "",
        **kwargs,
    ) -> Any:
        """Execute a tool function with tracing and error capture."""
        tool_name = getattr(tool_func, "__name__", str(tool_func))
        self._tool_calls_made += 1

        with start_span(
            f"tool.{tool_name}",
            {"agent": self.name, "tool": tool_name, "workflow_id": workflow_id},
        ):
            start = time.monotonic()
            try:
                result = await tool_func(*args, **kwargs)
                duration = int((time.monotonic() - start) * 1000)
                logger.info(
                    "Tool call succeeded",
                    agent=self.name,
                    tool=tool_name,
                    duration_ms=duration,
                )
                return result
            except Exception as exc:
                duration = int((time.monotonic() - start) * 1000)
                logger.error(
                    "Tool call failed",
                    agent=self.name,
                    tool=tool_name,
                    error=str(exc),
                    duration_ms=duration,
                )
                raise

    # ─── Memory Access ────────────────────────────────────────────────────────

    async def _get_similar_incidents(
        self, query: str, limit: int = 5
    ) -> list[dict[str, Any]]:
        """Retrieve semantically similar past incidents from Qdrant."""
        from app.memory.semantic_memory import search_similar_incidents
        return await search_similar_incidents(query=query, limit=limit)

    # ─── Result Builder ───────────────────────────────────────────────────────

    def _ok(self, data: dict[str, Any]) -> AgentResult:
        return AgentResult(
            agent_name=self.name,
            success=True,
            data=data,
            tool_calls_made=self._tool_calls_made,
        )

    def _fail(self, error: str, data: dict[str, Any] | None = None) -> AgentResult:
        logger.error("Agent failed", agent=self.name, error=error)
        return AgentResult(
            agent_name=self.name,
            success=False,
            data=data or {},
            error=error,
            tool_calls_made=self._tool_calls_made,
        )
