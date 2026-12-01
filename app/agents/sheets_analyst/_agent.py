"""Implementação interna do agente AGT-01 (Sheets Analyst)."""

from __future__ import annotations

from typing import AsyncIterator, Sequence

from portfolio_core import LLMProvider, Span
from portfolio_core.agent_loop import MAX_STEPS, AgentEvent, ToolResult, run_tool_loop

from app.domain.grounding import numbers_in_tool_result, unverified_numbers
from app.domain.models import Dataset

from ._prompt import build_system
from ._tools import TOOLS, execute_tool


def describe_agent() -> dict[str, object]:
    """Metadados públicos do agente AGT-01 (ficha resumida)."""
    return {
        "id": "AGT-01",
        "name": "sheets_analyst",
        "responsibility": "Responder perguntas analíticas sobre planilhas DuckDB somente leitura com SQL, gráficos e ancoragem.",
        "tools": [t["name"] for t in TOOLS],
        "max_steps": MAX_STEPS,
    }


async def run_agent(
    provider: LLMProvider,
    dataset: Dataset,
    history: Sequence[dict],
    *,
    max_steps: int = MAX_STEPS,
    trace: Span | None = None,
    model: str | None = None,
    model_parameters: dict | None = None,
) -> AsyncIterator[AgentEvent]:
    """Executa o loop ReAct do agente emitindo eventos delta | tool | chart | warning | done | error."""

    evidence: list[float] = []  # números que vieram de resultados de ferramentas nesta resposta

    def execute(name: str, args) -> ToolResult:
        outcome = execute_tool(dataset, name, args)
        if not outcome.is_error:
            evidence.extend(numbers_in_tool_result(outcome.content))
        events = [AgentEvent("chart", outcome.chart)] if outcome.chart else []
        return ToolResult(outcome.content, outcome.is_error, events, {"sql": outcome.sql})

    earlier = " ".join(m["content"] for m in history if isinstance(m.get("content"), str))

    charts = 0
    async for event in run_tool_loop(
        provider,
        system=build_system(dataset),
        history=history,
        tools=TOOLS,
        execute=execute,
        max_steps=max_steps,
        trace=trace,
        model=model,
        model_parameters=model_parameters,
    ):
        if event.kind == "chart":
            charts += 1
        elif event.kind == "done":
            event.data["queries"] = [c["meta"]["sql"] for c in event.data["calls"] if c["meta"].get("sql")]
            event.data["charts"] = charts
            unverified = unverified_numbers(event.data["answer"], evidence, earlier)
            event.data["unverified"] = unverified
            if unverified:
                yield AgentEvent("warning", {"unverified": unverified})
        yield event


class SheetsAnalystAgent:
    """Fachada orientada a objetos do agente AGT-01 (ADR-011: criar, transmitir, descrever)."""

    def __init__(
        self,
        provider: LLMProvider,
        *,
        model: str | None = None,
        model_parameters: dict | None = None,
        max_steps: int = MAX_STEPS,
    ) -> None:
        self._provider = provider
        self._model = model
        self._model_parameters = model_parameters
        self._max_steps = max_steps

    def describe(self) -> dict[str, object]:
        return describe_agent()

    def stream(
        self,
        dataset: Dataset,
        history: Sequence[dict],
        *,
        trace: Span | None = None,
    ) -> AsyncIterator[AgentEvent]:
        return run_agent(
            self._provider,
            dataset,
            history,
            max_steps=self._max_steps,
            trace=trace,
            model=self._model,
            model_parameters=self._model_parameters,
        )


def create_agent(
    provider: LLMProvider,
    *,
    model: str | None = None,
    model_parameters: dict | None = None,
    max_steps: int = MAX_STEPS,
) -> SheetsAnalystAgent:
    """Fábrica pública do agente AGT-01."""
    return SheetsAnalystAgent(
        provider,
        model=model,
        model_parameters=model_parameters,
        max_steps=max_steps,
    )
