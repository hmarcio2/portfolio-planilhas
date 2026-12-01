"""Casos de uso do protocolo Google Agent2Agent (A2A · Agent Card + JSON-RPC 2.0 + Tasks persistidas)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.core.errors import (
    AppError,
    InputError,
    TaskNotCancelableError,
    TaskNotFoundError,
    new_error_id,
)
from app.domain import A2ATaskState, AuthContext, TERMINAL_TASK_STATES, TaskRepositoryPort

from .query_uc import QueryOutcome, QueryUseCase


def build_agent_card(*, base_url: str, version: str) -> dict[str, Any]:
    """Gera o Agent Card compatível com a especificação Google A2A (`/.well-known/agent.json`)."""
    root = base_url.rstrip("/")
    return {
        "name": "Agente Analista de Planilhas",
        "description": (
            "Plataforma analítica multi-tenant com DuckDB somente leitura, "
            "catálogo semântico pgvector, JOIN multi-dataset, gráficos e ancoragem numérica."
        ),
        "url": f"{root}/a2a",
        "version": version,
        "protocolVersion": "0.2.5",
        "capabilities": {
            "streaming": True,
            "pushNotifications": False,
            "stateTransitionHistory": False,
        },
        "securitySchemes": {
            "apiKey": {
                "type": "apiKey",
                "in": "header",
                "name": "X-API-Key",
            }
        },
        "security": [{"apiKey": []}],
        "defaultInputModes": ["text/plain", "application/json"],
        "defaultOutputModes": ["text/plain", "application/json"],
        "skills": [
            {
                "id": "analyze_dataset",
                "name": "Analisar Datasets (SQL + JOIN)",
                "description": (
                    "Responde perguntas analíticas executando SQL DuckDB somente leitura sobre 1..5 "
                    "datasets do projeto (explícitos por ID/URN ou descobertos via pgvector), com ancoragem numérica."
                ),
                "tags": ["sql", "duckdb", "spreadsheets", "analytics", "join"],
                "examples": [
                    "Qual foi a receita total por região no último trimestre?",
                    "Cruze vendas e clientes para listar o top 5 segmentos por faturamento.",
                ],
            },
            {
                "id": "describe_schema",
                "name": "Inspecionar Esquemas e Metadados",
                "description": "Descreve tabelas, colunas, tipos e estatísticas de valores de datasets autorizados.",
                "tags": ["schema", "catalog", "metadata"],
                "examples": ["Quais colunas existem no dataset de vendas e quais valores distintos há em região?"],
            },
            {
                "id": "generate_chart_spec",
                "name": "Gerar Especificação de Gráfico",
                "description": "Gera especificação estruturada (bar, line, doughnut) a partir de agregações SQL verificadas.",
                "tags": ["charts", "visualization", "analytics"],
                "examples": ["Gere um gráfico de barras da receita mensal por categoria."],
            },
        ],
    }


def build_a2a_artifacts(
    *,
    answer: str,
    datasets_used: list[str],
    queries: list[str],
    charts: list[dict[str, Any]],
    unverified: list[str],
    conversation_id: str | None,
    trace_id: str | None,
    request_id: str,
) -> list[dict[str, Any]]:
    """Constrói os Artifacts estruturados padronizados no contrato A2A do Plano de Ação."""
    return [
        {
            "artifactId": "art_answer",
            "name": "answer",
            "parts": [{"kind": "text", "text": answer}],
        },
        {
            "artifactId": "art_analysis_metadata",
            "name": "analysis_metadata",
            "parts": [
                {
                    "kind": "data",
                    "data": {
                        "datasets_used": datasets_used,
                        "queries": queries,
                        "charts": charts,
                        "grounding": {
                            "verified": len(unverified) == 0,
                            "unverified_numbers": unverified,
                        },
                        "conversation_id": conversation_id,
                        "trace_id": trace_id,
                        "request_id": request_id,
                    },
                }
            ],
        },
    ]


def format_a2a_task(record: dict[str, Any]) -> dict[str, Any]:
    updated = record.get("updated_at")
    ts = updated.isoformat() if isinstance(updated, datetime) else datetime.now(timezone.utc).isoformat()
    out: dict[str, Any] = {
        "id": str(record["id"]),
        "contextId": record.get("context_id"),
        "kind": "task",
        "status": {
            "state": str(record["state"]),
            "timestamp": ts,
        },
        "artifacts": list(record.get("artifacts") or []),
    }
    if record.get("error_id"):
        out["status"]["error_id"] = record["error_id"]
    return out


def _extract_a2a_inputs(params: dict[str, Any]) -> dict[str, Any]:
    message = params.get("message")
    if not isinstance(message, dict):
        raise InputError("Parâmetro 'message' obrigatório no protocolo A2A.")
    parts = message.get("parts") or []
    texts: list[str] = []
    data_meta: dict[str, Any] = {}
    for part in parts:
        if not isinstance(part, dict):
            continue
        kind = part.get("kind") or part.get("type")
        if kind == "text" and isinstance(part.get("text"), str):
            texts.append(part["text"])
        elif kind == "data" and isinstance(part.get("data"), dict):
            data_meta.update(part["data"])

    question = "\n".join(t.strip() for t in texts if t.strip()).strip()
    if not question:
        raise InputError("A mensagem A2A deve conter ao menos uma part 'text' não vazia.")

    meta = dict(data_meta)
    if isinstance(params.get("metadata"), dict):
        meta.update(params["metadata"])
    if isinstance(message.get("metadata"), dict):
        meta.update(message["metadata"])

    raw_ids = meta.get("dataset_ids")
    dataset_ids: list[UUID] | None = None
    if raw_ids is not None:
        if not isinstance(raw_ids, list):
            raise InputError("metadata.dataset_ids deve ser uma lista de UUIDs.")
        try:
            dataset_ids = [UUID(str(x)) for x in raw_ids]
        except ValueError as exc:
            raise InputError("metadata.dataset_ids contém UUID inválido.") from exc

    raw_urns = meta.get("urns")
    urns: list[str] | None = None
    if raw_urns is not None:
        if not isinstance(raw_urns, list):
            raise InputError("metadata.urns deve ser uma lista de URNs.")
        urns = [str(u) for u in raw_urns]

    conv_id: UUID | None = None
    if meta.get("conversation_id"):
        try:
            conv_id = UUID(str(meta["conversation_id"]))
        except ValueError as exc:
            raise InputError("metadata.conversation_id inválido.") from exc

    max_datasets = int(meta.get("max_datasets", 5))
    context_id = message.get("contextId") or params.get("contextId")
    return {
        "question": question,
        "dataset_ids": dataset_ids,
        "urns": urns,
        "conversation_id": conv_id,
        "max_datasets": max(1, min(max_datasets, 5)),
        "context_id": str(context_id) if context_id is not None else None,
    }


class A2AUseCase:
    """Orquestra `message/send`, `message/stream`, `tasks/get` e `tasks/cancel` sobre `QueryUseCase`."""

    def __init__(self, *, tasks: TaskRepositoryPort, query_uc: QueryUseCase) -> None:
        self._tasks = tasks
        self._query_uc = query_uc
        self._cancel_events: dict[UUID, asyncio.Event] = {}

    async def message_send(
        self,
        ctx: AuthContext,
        *,
        params: dict[str, Any],
        request_id: str,
    ) -> dict[str, Any]:
        parsed = _extract_a2a_inputs(params)
        task = await self._tasks.create_task(
            project_id=ctx.project_id,
            context_id=parsed["context_id"],
            request_payload=params,
            state=A2ATaskState.SUBMITTED,
        )
        task_id: UUID = task["id"]
        cancel_ev = asyncio.Event()
        self._cancel_events[task_id] = cancel_ev

        try:
            await self._tasks.update_task(
                project_id=ctx.project_id,
                task_id=task_id,
                state=A2ATaskState.WORKING,
            )
            outcome: QueryOutcome = await self._query_uc.run_query(
                ctx,
                question=parsed["question"],
                request_id=request_id,
                channel="a2a",
                dataset_ids=parsed["dataset_ids"],
                urns=parsed["urns"],
                conversation_id=parsed["conversation_id"],
                max_datasets=parsed["max_datasets"],
                cancel_event=cancel_ev,
            )
            artifacts = build_a2a_artifacts(
                answer=outcome.answer,
                datasets_used=outcome.datasets_used,
                queries=outcome.queries,
                charts=outcome.charts,
                unverified=outcome.unverified,
                conversation_id=outcome.conversation_id,
                trace_id=outcome.trace_id,
                request_id=request_id,
            )
            final_state = A2ATaskState.CANCELED if cancel_ev.is_set() else A2ATaskState.COMPLETED
            updated = await self._tasks.update_task(
                project_id=ctx.project_id,
                task_id=task_id,
                state=final_state,
                artifacts=artifacts,
            )
            return format_a2a_task(updated or task)
        except AppError:
            err_id = new_error_id()
            await self._tasks.update_task(
                project_id=ctx.project_id,
                task_id=task_id,
                state=A2ATaskState.FAILED,
                error_id=err_id,
            )
            raise
        finally:
            self._cancel_events.pop(task_id, None)

    async def message_stream(
        self,
        ctx: AuthContext,
        *,
        rpc_id: str | int | None,
        params: dict[str, Any],
        request_id: str,
    ) -> AsyncIterator[dict[str, Any]]:
        parsed = _extract_a2a_inputs(params)
        task = await self._tasks.create_task(
            project_id=ctx.project_id,
            context_id=parsed["context_id"],
            request_payload=params,
            state=A2ATaskState.SUBMITTED,
        )
        task_id: UUID = task["id"]
        cancel_ev = asyncio.Event()
        self._cancel_events[task_id] = cancel_ev

        try:
            await self._tasks.update_task(
                project_id=ctx.project_id,
                task_id=task_id,
                state=A2ATaskState.WORKING,
            )
            yield {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "kind": "status-update",
                    "taskId": str(task_id),
                    "contextId": parsed["context_id"],
                    "status": {
                        "state": A2ATaskState.WORKING.value,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                    "final": False,
                },
            }

            async for ev in self._query_uc.stream_query(
                ctx,
                question=parsed["question"],
                request_id=request_id,
                channel="a2a",
                dataset_ids=parsed["dataset_ids"],
                urns=parsed["urns"],
                conversation_id=parsed["conversation_id"],
                max_datasets=parsed["max_datasets"],
                cancel_event=cancel_ev,
            ):
                if ev.kind == "delta":
                    yield {
                        "jsonrpc": "2.0",
                        "id": rpc_id,
                        "result": {
                            "kind": "artifact-update",
                            "taskId": str(task_id),
                            "contextId": parsed["context_id"],
                            "artifact": {
                                "artifactId": "art_answer",
                                "name": "answer",
                                "parts": [{"kind": "text", "text": str(ev.data.get("text", ""))}],
                            },
                            "append": True,
                            "lastChunk": False,
                        },
                    }
                elif ev.kind == "done":
                    artifacts = build_a2a_artifacts(
                        answer=ev.data["answer"],
                        datasets_used=list(ev.data["datasets_used"]),
                        queries=list(ev.data["queries"]),
                        charts=list(ev.data["charts"]),
                        unverified=list(ev.data["unverified"]),
                        conversation_id=ev.data.get("conversation_id"),
                        trace_id=ev.data.get("trace_id"),
                        request_id=request_id,
                    )
                    await self._tasks.update_task(
                        project_id=ctx.project_id,
                        task_id=task_id,
                        state=A2ATaskState.COMPLETED,
                        artifacts=artifacts,
                    )
                    for art in artifacts:
                        yield {
                            "jsonrpc": "2.0",
                            "id": rpc_id,
                            "result": {
                                "kind": "artifact-update",
                                "taskId": str(task_id),
                                "contextId": parsed["context_id"],
                                "artifact": art,
                                "append": False,
                                "lastChunk": True,
                            },
                        }
                    yield {
                        "jsonrpc": "2.0",
                        "id": rpc_id,
                        "result": {
                            "kind": "status-update",
                            "taskId": str(task_id),
                            "contextId": parsed["context_id"],
                            "status": {
                                "state": A2ATaskState.COMPLETED.value,
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                            },
                            "final": True,
                        },
                    }
                elif ev.kind == "canceled":
                    await self._tasks.update_task(
                        project_id=ctx.project_id,
                        task_id=task_id,
                        state=A2ATaskState.CANCELED,
                    )
                    yield {
                        "jsonrpc": "2.0",
                        "id": rpc_id,
                        "result": {
                            "kind": "status-update",
                            "taskId": str(task_id),
                            "contextId": parsed["context_id"],
                            "status": {
                                "state": A2ATaskState.CANCELED.value,
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                            },
                            "final": True,
                        },
                    }
                elif ev.kind == "error":
                    await self._tasks.update_task(
                        project_id=ctx.project_id,
                        task_id=task_id,
                        state=A2ATaskState.FAILED,
                        error_id=ev.data.get("error_id"),
                    )
                    yield {
                        "jsonrpc": "2.0",
                        "id": rpc_id,
                        "result": {
                            "kind": "status-update",
                            "taskId": str(task_id),
                            "contextId": parsed["context_id"],
                            "status": {
                                "state": A2ATaskState.FAILED.value,
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                                "error_id": ev.data.get("error_id"),
                            },
                            "final": True,
                        },
                    }
        finally:
            self._cancel_events.pop(task_id, None)

    async def tasks_get(self, ctx: AuthContext, *, params: dict[str, Any]) -> dict[str, Any]:
        raw_id = params.get("id")
        if not raw_id:
            raise InputError("Parâmetro 'id' obrigatório em tasks/get.")
        try:
            task_id = UUID(str(raw_id))
        except ValueError as exc:
            raise InputError("Task id inválido.") from exc
        record = await self._tasks.get_task(project_id=ctx.project_id, task_id=task_id)
        if record is None:
            raise TaskNotFoundError("Task A2A não encontrada neste projeto.")
        return format_a2a_task(record)

    async def tasks_cancel(self, ctx: AuthContext, *, params: dict[str, Any]) -> dict[str, Any]:
        raw_id = params.get("id")
        if not raw_id:
            raise InputError("Parâmetro 'id' obrigatório em tasks/cancel.")
        try:
            task_id = UUID(str(raw_id))
        except ValueError as exc:
            raise InputError("Task id inválido.") from exc
        record = await self._tasks.get_task(project_id=ctx.project_id, task_id=task_id)
        if record is None:
            raise TaskNotFoundError("Task A2A não encontrada neste projeto.")
        current_state = A2ATaskState(record["state"])
        if current_state in TERMINAL_TASK_STATES:
            raise TaskNotCancelableError(
                f"A Task já atingiu estado terminal ('{current_state.value}') e não pode ser cancelada."
            )
        ev = self._cancel_events.get(task_id)
        if ev is not None:
            ev.set()
        updated = await self._tasks.update_task(
            project_id=ctx.project_id,
            task_id=task_id,
            state=A2ATaskState.CANCELED,
        )
        return format_a2a_task(updated or record)
