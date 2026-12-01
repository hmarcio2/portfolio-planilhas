"""Rotas REST/SSE de consulta analítica (`/api/v1/query`), relatório `.md` e feedback v1 (`/api/v1/feedback`)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

from portfolio_core import sse_event

from app.core.errors import NotFoundError, RateLimitError, ServiceUnavailableError
from app.core.middleware import get_request_id
from app.domain import AuthContext, AuthScope

from .auth import _extract_api_key, require_project_auth
from .dependencies import AppContainer


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    dataset_ids: list[UUID] | None = Field(default=None, max_length=5)
    urns: list[str] | None = Field(default=None, max_length=5)
    conversation_id: UUID | None = None
    max_datasets: int = Field(default=5, ge=1, le=5)
    stream: bool = False


class V1FeedbackRequest(BaseModel):
    trace_id: str = Field(min_length=1, max_length=64)
    helpful: bool
    comment: str | None = Field(default=None, max_length=500)
    session_id: str | None = Field(default=None, max_length=64)


def build_query_router(container: AppContainer) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["query", "reports", "feedback"])

    def _uc():
        if container.query_uc is None:
            raise ServiceUnavailableError(
                "Serviço de consulta analítica v2.0 indisponível nesta instância.",
                code="QUERY_UNAVAILABLE",
                retryable=False,
            )
        return container.query_uc

    @router.post("/query")
    async def query_datasets(
        body: QueryRequest,
        request: Request,
        ctx: AuthContext = Depends(require_project_auth(AuthScope.AGENT_QUERY)),
    ):
        request_id = get_request_id(request)
        uc = _uc()

        if not body.stream:
            outcome = await uc.run_query(
                ctx,
                question=body.question,
                request_id=request_id,
                channel="rest",
                dataset_ids=body.dataset_ids,
                urns=body.urns,
                conversation_id=body.conversation_id,
                max_datasets=body.max_datasets,
            )
            return {
                "answer": outcome.answer,
                "datasets_used": outcome.datasets_used,
                "queries": outcome.queries,
                "charts": outcome.charts,
                "grounding": {
                    "verified": len(outcome.unverified) == 0,
                    "unverified_numbers": outcome.unverified,
                },
                "conversation_id": outcome.conversation_id,
                "trace_id": outcome.trace_id,
                "request_id": outcome.request_id,
                "usage": {
                    "input_tokens": outcome.input_tokens,
                    "output_tokens": outcome.output_tokens,
                    "cost_usd": float(outcome.cost_usd),
                },
            }

        # Valida cota e datasets antes de abrir os headers SSE (garante 404/429 HTTP reais)
        stream_gen = uc.stream_query(
            ctx,
            question=body.question,
            request_id=request_id,
            channel="rest",
            dataset_ids=body.dataset_ids,
            urns=body.urns,
            conversation_id=body.conversation_id,
            max_datasets=body.max_datasets,
        )
        first_event = await anext(stream_gen)

        async def _sse():
            yield sse_event(first_event.kind, first_event.data)
            async for ev in stream_gen:
                yield sse_event(ev.kind, ev.data)

        return StreamingResponse(
            _sse(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "X-Request-ID": request_id,
            },
        )

    @router.get("/conversations/{cid}/report.md")
    async def conversation_report(
        cid: UUID,
        ctx: AuthContext = Depends(require_project_auth(AuthScope.DATASETS_READ)),
    ):
        markdown = await _uc().render_report(ctx, conversation_id=cid)
        return PlainTextResponse(
            markdown,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="analise.md"'},
        )

    @router.post("/feedback")
    async def feedback_v1(body: V1FeedbackRequest, request: Request):
        client_host = request.client.host if request.client else "unknown"
        allowed, retry_after = container.feedback_limiter.check(client_host)
        if not allowed:
            raise RateLimitError(
                "Muitos envios de feedback em pouco tempo. Aguarde um instante.",
                headers={"Retry-After": str(int(retry_after) + 1)},
            )

        scope_key: str | None = body.session_id
        raw_key = _extract_api_key(request)
        if raw_key and container.tenancy_uc is not None:
            ctx = await container.tenancy_uc.authenticate(raw_key)
            scope_key = str(ctx.project_id)

        if not scope_key or not container.issued_traces.has(scope_key, body.trace_id):
            raise NotFoundError("Feedback indisponível para esta conversa.", code="TRACE_NOT_FOUND")

        container.tracer.score_trace(
            body.trace_id,
            "user_feedback",
            1.0 if body.helpful else 0.0,
            data_type="BOOLEAN",
            comment=(body.comment or "").strip() or None,
        )
        return {"recorded": True}

    return router
