"""Rotas HTTP/SSE do Agente Analista de Planilhas."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from pathlib import Path

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

from portfolio_core import LLMError, Usage, sse_event
from portfolio_core.tracing import log_llm_call

from app.agents.sheets_analyst import evaluate_turn
from app.core.errors import (
    InputError,
    NotFoundError,
    RateLimitError,
    ServiceUnavailableError,
    UploadInvalidError,
    build_public_error,
    new_error_id,
)
from app.core.middleware import get_request_id
from app.domain import StoreFull, UploadError, build_report

from .dependencies import AppContainer

logger = logging.getLogger("portfolio.sheets")


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)


class FeedbackRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    trace_id: str = Field(min_length=1, max_length=64)
    helpful: bool
    comment: str | None = Field(default=None, max_length=500)


def build_router(container: AppContainer) -> APIRouter:
    router = APIRouter()
    settings = container.config.llm
    store = container.store
    sessions = container.sessions
    tracer = container.tracer
    issued = container.issued_traces

    def client_key(request: Request) -> str:
        if settings.trust_proxy:
            forwarded = request.headers.get("x-forwarded-for", "")
            if forwarded:
                return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _check_storage() -> str:
        if container.config.storage_backend == "s3":
            return "configured"
        root = Path(container.config.storage_root)
        try:
            root.mkdir(parents=True, exist_ok=True)
            return "ok" if os.access(root, os.W_OK) else "error"
        except OSError:
            return "error"

    @router.get("/health")
    async def health():
        db_status = "disabled"
        if container.db is not None:
            db_status = "ok" if await container.db.ping() else "error"
        storage_status = await asyncio.to_thread(_check_storage)
        healthy = db_status in {"ok", "disabled"} and storage_status in {"ok", "configured"}
        payload = {
            "status": "ok" if healthy else "degraded",
            "db": db_status,
            "storage": storage_status,
            "sessions": len(store),
            "provider": type(container.provider).__name__,
            "version": container.config.app_version,
            "agent": container.agent.describe()["id"],
        }
        return JSONResponse(payload, status_code=200 if healthy else 503)

    @router.post("/upload")
    async def upload(request: Request, file: UploadFile = File(...)):
        allowed, retry_after = container.upload_limiter.check(client_key(request))
        if not allowed:
            raise RateLimitError(
                "Muitos envios em pouco tempo. Aguarde um instante.",
                headers={"Retry-After": str(int(retry_after) + 1)},
            )
        limit = store.limits.max_bytes
        data = await file.read(limit + 1)
        try:
            dataset = await asyncio.to_thread(store.create, file.filename or "planilha", data)
        except UploadError as exc:
            raise UploadInvalidError(str(exc)) from exc
        except StoreFull as exc:
            raise ServiceUnavailableError(str(exc)) from exc
        return {
            "session_id": dataset.session_id,
            "filename": dataset.filename,
            "tables": [t.as_dict() for t in dataset.tables],
            "ttl_minutes": int(store.limits.ttl_seconds // 60),
        }

    @router.post("/chat")
    async def chat(body: ChatRequest, request: Request):
        request_id = get_request_id(request)
        dataset = store.get(body.session_id)
        if dataset is None:
            raise NotFoundError(
                "Sessão não encontrada ou expirada. Envie a planilha novamente.",
                code="SESSION_NOT_FOUND",
            )
        message = body.message.strip()
        if not message or len(message) > settings.max_message_chars:
            raise InputError(f"A pergunta deve ter entre 1 e {settings.max_message_chars} caracteres.")
        allowed, retry_after = container.chat_limiter.check(client_key(request))
        if not allowed:
            raise RateLimitError(
                "Muitas mensagens em pouco tempo. Aguarde um instante.",
                headers={"Retry-After": str(int(retry_after) + 1)},
            )
        if not container.budget.try_consume():
            raise RateLimitError(
                "O limite diário de análises desta demo foi atingido. Volte amanhã!",
                code="DAILY_BUDGET_EXCEEDED",
                retryable=False,
            )

        sid = body.session_id
        sessions.append(sid, "user", message)
        history = sessions.history(sid)

        # Sem nome do arquivo (pode ter dado pessoal): só formato da planilha e request_id.
        trace = tracer.start(
            "sheet-turn",
            session_id=sid,
            input=message,
            metadata={
                "app": container.config.app_name,
                "provider": settings.provider,
                "model": settings.model,
                "request_id": request_id,
                "tables": len(dataset.tables),
                "rows": sum(t.rows for t in dataset.tables),
                "turn": sum(m["role"] == "user" for m in history),
            },
        )
        if trace.trace_id:
            issued.add(sid, trace.trace_id)

        async def events():
            meta = {"session_id": sid, "request_id": request_id}
            if trace.trace_id:
                meta["trace_id"] = trace.trace_id
            yield sse_event("meta", meta)
            started = time.monotonic()
            usage, stop_reason = None, None
            answer, calls, unverified, queries = "", [], [], []
            outcome = {"level": None, "status": None}
            stream_reason = "client_cancel"
            try:
                async for ev in container.agent.stream(dataset, history, trace=trace):
                    if ev.kind == "done":
                        stream_reason = "completed"
                        usage, stop_reason = ev.data["usage"], ev.data["stop_reason"]
                        answer, calls = ev.data["answer"], ev.data["calls"]
                        unverified, queries = ev.data["unverified"], ev.data["queries"]
                        sessions.append(sid, "assistant", ev.data["answer"])
                        dataset.report.append(
                            {
                                "question": message,
                                "answer": ev.data["answer"],
                                "queries": ev.data["queries"],
                                "charts": ev.data["charts"],
                                "unverified": ev.data["unverified"],
                            }
                        )
                        yield sse_event("done", {"queries": len(ev.data["queries"]), "request_id": request_id})
                    elif ev.kind == "error":
                        stream_reason = "agent_error"
                        sessions.drop_last(sid)
                        error_id = new_error_id()
                        outcome.update(level="ERROR", status=str(ev.data.get("error"))[:300])
                        err_payload = build_public_error(
                            message=str(ev.data.get("error") or "Erro durante a análise."),
                            code="LLM_UNAVAILABLE",
                            error_id=error_id,
                            request_id=request_id,
                            retryable=True,
                        )
                        yield sse_event("error", err_payload)
                    else:
                        yield sse_event(ev.kind, ev.data)
            except LLMError as exc:
                stream_reason = "llm_error"
                error_id = new_error_id()
                logger.exception(
                    json.dumps(
                        {
                            "event": "stream.llm_error",
                            "error_id": error_id,
                            "request_id": request_id,
                            "error_type": type(exc).__name__,
                        },
                        ensure_ascii=False,
                    )
                )
                sessions.drop_last(sid)
                log_llm_call(
                    app=container.config.app_name,
                    model=settings.model,
                    latency_s=time.monotonic() - started,
                    usage=usage or Usage(),
                    stop_reason=None,
                    error=type(exc).__name__,
                )
                outcome.update(level="ERROR", status=f"{type(exc).__name__}: {exc}"[:300])
                err_payload = build_public_error(
                    message="Não consegui analisar agora. Tente novamente em instantes.",
                    code="LLM_UNAVAILABLE",
                    error_id=error_id,
                    request_id=request_id,
                    retryable=True,
                )
                yield sse_event("error", err_payload)
                return
            finally:
                # Também roda se o visitante cancelar/fechar a página no meio do stream (PD-04).
                latency = round(time.monotonic() - started, 3)
                logger.info(
                    json.dumps(
                        {
                            "event": "stream.end",
                            "request_id": request_id,
                            "reason": stream_reason,
                            "latency_s": latency,
                            "queries": len(queries),
                        },
                        ensure_ascii=False,
                    )
                )
                trace.update(
                    output=answer or None,
                    level=outcome["level"],
                    status_message=outcome["status"],
                    metadata={
                        "queries": len(queries),
                        "tool_calls": len(calls),
                        "stop_reason": stop_reason,
                        "latency_s": latency,
                        "stream_reason": stream_reason,
                        "request_id": request_id,
                    },
                )
                for score in evaluate_turn(
                    answer=answer,
                    calls=calls,
                    unverified=unverified,
                    failed=outcome["level"] == "ERROR",
                ):
                    trace.score(score.name, score.value, data_type=score.data_type, comment=score.comment)
                trace.end()
            if usage is not None:
                log_llm_call(
                    app=container.config.app_name,
                    model=settings.model,
                    latency_s=time.monotonic() - started,
                    usage=usage,
                    stop_reason=stop_reason,
                )

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "X-Request-ID": request_id,
            },
        )

    @router.post("/feedback")
    async def feedback(body: FeedbackRequest, request: Request):
        allowed, retry_after = container.feedback_limiter.check(client_key(request))
        if not allowed:
            raise RateLimitError(
                "Muitos envios de feedback em pouco tempo. Aguarde um instante.",
                headers={"Retry-After": str(int(retry_after) + 1)},
            )
        if not issued.has(body.session_id, body.trace_id):
            raise NotFoundError(
                "Feedback indisponível para esta conversa.",
                code="TRACE_NOT_FOUND",
            )
        tracer.score_trace(
            body.trace_id,
            "user_feedback",
            1.0 if body.helpful else 0.0,
            data_type="BOOLEAN",
            comment=(body.comment or "").strip() or None,
        )
        return {"recorded": True}

    @router.get("/sessions/{session_id}/report.md")
    def report(session_id: str):
        dataset = store.get(session_id)
        if dataset is None:
            raise NotFoundError("Sessão não encontrada ou expirada.", code="SESSION_NOT_FOUND")
        return PlainTextResponse(
            build_report(dataset),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="analise.md"'},
        )

    @router.delete("/sessions/{session_id}")
    def delete_session(session_id: str):
        deleted = store.delete(session_id)
        issued.remove_session(session_id)
        return JSONResponse({"deleted": deleted}, status_code=200 if deleted else 404)

    return router


def build_demo_router(container: AppContainer) -> APIRouter:
    """Expõe o modo demo efêmero no prefixo canônico `/api/v1/demo/*` (RF-08, T-12)."""
    base = build_router(container)
    sub = APIRouter()
    for route in base.routes:
        if getattr(route, "path", "") in {
            "/upload",
            "/chat",
            "/sessions/{session_id}/report.md",
            "/sessions/{session_id}",
        }:
            sub.routes.append(route)
    demo = APIRouter(prefix="/api/v1/demo", tags=["demo"])
    demo.include_router(sub)
    return demo
