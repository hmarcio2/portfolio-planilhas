"""Caso de uso unificado de análise multi-dataset (`query_uc` · usado por REST/SSE e Google A2A)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any
from uuid import UUID

from portfolio_core import LLMError, Tracer, Usage

from app.agents.sheets_analyst import SheetsAnalystAgent, evaluate_turn
from app.core.errors import InputError, NotFoundError, ServiceUnavailableError, build_public_error, new_error_id
from app.domain import (
    AuthContext,
    ConversationRepositoryPort,
    DatasetMount,
    build_conversation_report,
)

from .ingestion_uc import IngestionUseCase
from .tenancy_uc import TenancyUseCase

# Tabela de preços datada (2026-11-30 · USD por 1M tokens) para contabilização de `usage_events`
_PRICING_PER_MILLION: dict[str, tuple[float, float]] = {
    "gemini-flash-lite-latest": (0.10, 0.40),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-flash": (0.30, 2.50),
    "claude-haiku-4-5": (1.00, 5.00),
}


def estimate_query_cost_usd(model: str | None, input_tokens: int, output_tokens: int) -> Decimal:
    key = (model or "").strip().lower()
    if key.startswith("ollama") or key in {"", "echo", "default"}:
        return Decimal("0")
    in_rate, out_rate = _PRICING_PER_MILLION.get(key, (0.10, 0.40))
    cost = (input_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate
    return Decimal(f"{cost:.6f}")


@dataclass
class QueryEvent:
    kind: str
    data: dict[str, Any]


@dataclass
class QueryOutcome:
    answer: str
    datasets_used: list[str]
    queries: list[str]
    charts: list[dict[str, Any]]
    unverified: list[str]
    conversation_id: str
    request_id: str
    trace_id: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = field(default_factory=lambda: Decimal("0"))
    latency_s: float = 0.0


class QueryUseCase:
    """Orquestra cota, resolução de 1..5 datasets, DuckDB travado, agente AGT-01, conversa e uso."""

    def __init__(
        self,
        *,
        tenancy_uc: TenancyUseCase,
        ingestion_uc: IngestionUseCase,
        engine: Any,  # DuckDBSandboxEngine (QueryEnginePort + mount_session)
        conversations: ConversationRepositoryPort,
        agent: SheetsAnalystAgent,
        tracer: Tracer,
        model_name: str | None = None,
        issued_traces: Any | None = None,
        max_message_chars: int = 4000,
    ) -> None:
        self._tenancy = tenancy_uc
        self._ingestion = ingestion_uc
        self._engine = engine
        self._conversations = conversations
        self._agent = agent
        self._tracer = tracer
        self._model_name = model_name
        self._issued_traces = issued_traces
        self._max_message_chars = max_message_chars

    async def stream_query(
        self,
        ctx: AuthContext,
        *,
        question: str,
        request_id: str,
        channel: str = "rest",
        dataset_ids: Sequence[UUID] | None = None,
        urns: Sequence[str] | None = None,
        conversation_id: UUID | None = None,
        max_datasets: int = 5,
        cancel_event: asyncio.Event | None = None,
    ) -> AsyncIterator[QueryEvent]:
        clean_q = question.strip()
        if not clean_q or len(clean_q) > self._max_message_chars:
            raise InputError(f"A pergunta deve ter entre 1 e {self._max_message_chars} caracteres.")

        await self._tenancy.assert_quota_available(ctx)
        mounts: list[DatasetMount] = await self._ingestion.resolve_mounts(
            ctx,
            question=clean_q,
            dataset_ids=dataset_ids,
            urns=urns,
            max_datasets=max_datasets,
        )

        existing_messages: list[dict[str, Any]] = []
        if conversation_id is not None:
            conv = await self._conversations.get_conversation(
                project_id=ctx.project_id,
                conversation_id=conversation_id,
            )
            if conv is not None:
                existing_messages = list(conv["messages"])[-16:]

        history = [*existing_messages, {"role": "user", "content": clean_q}]
        datasets_used = [str(m.urn) for m in mounts]
        trace = self._tracer.start(
            "sheet-query-v2",
            session_id=str(conversation_id or ctx.project_id),
            input=clean_q,
            metadata={
                "tenant": ctx.tenant_slug,
                "project": ctx.project_slug,
                "channel": channel,
                "request_id": request_id,
                "datasets_count": len(mounts),
                "datasets": datasets_used,
            },
        )
        if trace.trace_id and self._issued_traces is not None:
            self._issued_traces.add(str(ctx.project_id), trace.trace_id)

        meta: dict[str, Any] = {
            "request_id": request_id,
            "channel": channel,
            "datasets_used": datasets_used,
        }
        if trace.trace_id:
            meta["trace_id"] = trace.trace_id
        if conversation_id is not None:
            meta["conversation_id"] = str(conversation_id)

        yield QueryEvent("meta", meta)
        yield QueryEvent(
            "datasets",
            {
                "datasets": [
                    {
                        "dataset_id": str(m.dataset_id),
                        "urn": str(m.urn),
                        "version": m.version,
                        "tables": [t.as_dict() for t in m.tables],
                    }
                    for m in mounts
                ]
            },
        )

        started = time.monotonic()
        answer = ""
        queries: list[str] = []
        charts: list[dict[str, Any]] = []
        unverified: list[str] = []
        calls: list[dict[str, Any]] = []
        usage = Usage()
        stop_reason: str | None = None
        outcome_level: str | None = None
        outcome_status: str | None = None

        try:
            async with self._engine.mount_session(mounts) as mounted_dataset:
                async for ev in self._agent.stream(mounted_dataset, history, trace=trace):
                    if cancel_event is not None and cancel_event.is_set():
                        yield QueryEvent("canceled", {"request_id": request_id})
                        return
                    if ev.kind == "chart":
                        charts.append(ev.data)
                        yield QueryEvent("chart", ev.data)
                    elif ev.kind == "done":
                        answer = str(ev.data.get("answer", ""))
                        queries = list(ev.data.get("queries", []))
                        unverified = list(ev.data.get("unverified", []))
                        calls = list(ev.data.get("calls", []))
                        usage = ev.data.get("usage") or Usage()
                        stop_reason = ev.data.get("stop_reason")

                        saved_conv = await self._conversations.append_turn(
                            project_id=ctx.project_id,
                            conversation_id=conversation_id,
                            messages=[
                                {"role": "user", "content": clean_q},
                                {"role": "assistant", "content": answer},
                            ],
                            report_entry={
                                "question": clean_q,
                                "answer": answer,
                                "datasets_used": datasets_used,
                                "queries": queries,
                                "charts": charts,
                                "unverified": unverified,
                            },
                        )
                        cost = estimate_query_cost_usd(
                            self._model_name,
                            getattr(usage, "input_tokens", 0),
                            getattr(usage, "output_tokens", 0),
                        )
                        await self._tenancy.record_usage(
                            project_id=ctx.project_id,
                            channel=channel,
                            input_tokens=int(getattr(usage, "input_tokens", 0)),
                            output_tokens=int(getattr(usage, "output_tokens", 0)),
                            cost_usd=cost,
                        )
                        yield QueryEvent(
                            "done",
                            {
                                "conversation_id": str(saved_conv["id"]),
                                "request_id": request_id,
                                "trace_id": trace.trace_id,
                                "answer": answer,
                                "datasets_used": datasets_used,
                                "queries": queries,
                                "charts": charts,
                                "unverified": unverified,
                                "input_tokens": int(getattr(usage, "input_tokens", 0)),
                                "output_tokens": int(getattr(usage, "output_tokens", 0)),
                                "cost_usd": float(cost),
                                "latency_s": round(time.monotonic() - started, 3),
                            },
                        )
                    elif ev.kind == "error":
                        outcome_level = "ERROR"
                        outcome_status = str(ev.data.get("error"))[:300]
                        err_id = new_error_id()
                        yield QueryEvent(
                            "error",
                            build_public_error(
                                message=str(ev.data.get("error") or "Erro durante a análise."),
                                code="LLM_UNAVAILABLE",
                                error_id=err_id,
                                request_id=request_id,
                                retryable=True,
                            ),
                        )
                    else:
                        yield QueryEvent(ev.kind, ev.data)
        except LLMError as exc:
            outcome_level = "ERROR"
            outcome_status = f"{type(exc).__name__}: {exc}"[:300]
            err_id = new_error_id()
            yield QueryEvent(
                "error",
                build_public_error(
                    message="Provedor de IA temporariamente indisponível. Tente novamente.",
                    code="LLM_UNAVAILABLE",
                    error_id=err_id,
                    request_id=request_id,
                    retryable=True,
                ),
            )
        finally:
            trace.update(
                output=answer or None,
                level=outcome_level,
                status_message=outcome_status,
                metadata={
                    "queries": len(queries),
                    "tool_calls": len(calls),
                    "stop_reason": stop_reason,
                    "latency_s": round(time.monotonic() - started, 3),
                    "request_id": request_id,
                    "channel": channel,
                },
            )
            for score in evaluate_turn(
                answer=answer,
                calls=calls,
                unverified=unverified,
                failed=outcome_level == "ERROR",
            ):
                trace.score(score.name, score.value, data_type=score.data_type, comment=score.comment)
            trace.end()

    async def run_query(
        self,
        ctx: AuthContext,
        *,
        question: str,
        request_id: str,
        channel: str = "rest",
        dataset_ids: Sequence[UUID] | None = None,
        urns: Sequence[str] | None = None,
        conversation_id: UUID | None = None,
        max_datasets: int = 5,
        cancel_event: asyncio.Event | None = None,
    ) -> QueryOutcome:
        done_payload: dict[str, Any] | None = None
        error_payload: dict[str, Any] | None = None

        async for ev in self.stream_query(
            ctx,
            question=question,
            request_id=request_id,
            channel=channel,
            dataset_ids=dataset_ids,
            urns=urns,
            conversation_id=conversation_id,
            max_datasets=max_datasets,
            cancel_event=cancel_event,
        ):
            if ev.kind == "done":
                done_payload = ev.data
            elif ev.kind == "error":
                error_payload = ev.data

        if error_payload is not None:
            raise ServiceUnavailableError(
                str(error_payload.get("error") or "Provedor de IA temporariamente indisponível."),
                code=str(error_payload.get("code") or "LLM_UNAVAILABLE"),
                retryable=bool(error_payload.get("retryable", True)),
            )
        if done_payload is None:
            raise ServiceUnavailableError("A análise não produziu resultado final.", code="LLM_UNAVAILABLE")

        return QueryOutcome(
            answer=done_payload["answer"],
            datasets_used=list(done_payload["datasets_used"]),
            queries=list(done_payload["queries"]),
            charts=list(done_payload["charts"]),
            unverified=list(done_payload["unverified"]),
            conversation_id=done_payload["conversation_id"],
            request_id=request_id,
            trace_id=done_payload.get("trace_id"),
            input_tokens=int(done_payload.get("input_tokens", 0)),
            output_tokens=int(done_payload.get("output_tokens", 0)),
            cost_usd=Decimal(str(done_payload.get("cost_usd", 0))),
            latency_s=float(done_payload.get("latency_s", 0.0)),
        )

    async def render_report(self, ctx: AuthContext, *, conversation_id: UUID) -> str:
        conv = await self._conversations.get_conversation(
            project_id=ctx.project_id,
            conversation_id=conversation_id,
        )
        if conv is None:
            raise NotFoundError("Conversa não encontrada neste projeto.", code="CONVERSATION_NOT_FOUND")
        return build_conversation_report(
            f"{ctx.tenant_slug}/{ctx.project_slug} ({conversation_id})",
            conv["report_entries"],
        )
