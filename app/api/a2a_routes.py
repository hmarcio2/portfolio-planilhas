"""Adaptador HTTP/JSON-RPC 2.0 do protocolo Google Agent2Agent (`/.well-known/agent.json` e `POST /a2a`)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.application.a2a_uc import build_agent_card
from app.core.errors import (
    AppError,
    InputError,
    ServiceUnavailableError,
    build_jsonrpc_error,
    new_error_id,
    to_jsonrpc_error,
)
from app.core.middleware import get_request_id
from app.domain import AuthScope

from .auth import _extract_api_key
from .dependencies import AppContainer


def build_a2a_router(container: AppContainer) -> APIRouter:
    router = APIRouter(tags=["a2a"])

    @router.get("/.well-known/agent.json")
    async def agent_card(request: Request):
        base = str(request.base_url).rstrip("/")
        return build_agent_card(base_url=base, version=container.config.app_version)

    @router.post("/a2a")
    async def a2a_rpc(request: Request):
        request_id = get_request_id(request)
        rpc_id: str | int | None = None

        try:
            body: Any = await request.json()
        except Exception:
            payload = build_jsonrpc_error(
                rpc_id=None,
                message="JSON inválido na requisição JSON-RPC 2.0.",
                code="INVALID_INPUT",
                jsonrpc_code=-32700,
                error_id=new_error_id(),
                request_id=request_id,
            )
            return JSONResponse(payload, status_code=400, headers={"X-Request-ID": request_id})

        if not isinstance(body, dict) or body.get("jsonrpc") != "2.0" or not isinstance(body.get("method"), str):
            payload = build_jsonrpc_error(
                rpc_id=body.get("id") if isinstance(body, dict) else None,
                message="Envelope JSON-RPC 2.0 inválido.",
                code="INVALID_INPUT",
                jsonrpc_code=-32600,
                error_id=new_error_id(),
                request_id=request_id,
            )
            return JSONResponse(payload, status_code=400, headers={"X-Request-ID": request_id})

        rpc_id = body.get("id")
        method = body["method"]
        params = body.get("params") or {}
        if not isinstance(params, dict):
            payload = build_jsonrpc_error(
                rpc_id=rpc_id,
                message="Campo 'params' deve ser um objeto JSON.",
                code="INVALID_INPUT",
                jsonrpc_code=-32602,
                error_id=new_error_id(),
                request_id=request_id,
            )
            return JSONResponse(payload, status_code=400, headers={"X-Request-ID": request_id})

        try:
            if container.tenancy_uc is None or container.a2a_uc is None:
                raise ServiceUnavailableError(
                    "Protocolo A2A não está habilitado nesta instância.",
                    code="A2A_UNAVAILABLE",
                    retryable=False,
                )

            raw_key = _extract_api_key(request)
            ctx = await container.tenancy_uc.authenticate(raw_key, required_scope=AuthScope.AGENT_QUERY)

            if method == "message/send":
                result = await container.a2a_uc.message_send(ctx, params=params, request_id=request_id)
                return JSONResponse(
                    {"jsonrpc": "2.0", "id": rpc_id, "result": result},
                    headers={"X-Request-ID": request_id},
                )

            if method == "message/stream":
                stream = container.a2a_uc.message_stream(
                    ctx,
                    rpc_id=rpc_id,
                    params=params,
                    request_id=request_id,
                )
                first = await anext(stream)

                async def _sse():
                    yield f"data: {json.dumps(first, ensure_ascii=False)}\n\n"
                    async for item in stream:
                        yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"

                return StreamingResponse(
                    _sse(),
                    media_type="text/event-stream",
                    headers={
                        "Cache-Control": "no-cache",
                        "X-Accel-Buffering": "no",
                        "X-Request-ID": request_id,
                    },
                )

            if method == "tasks/get":
                result = await container.a2a_uc.tasks_get(ctx, params=params)
                return JSONResponse(
                    {"jsonrpc": "2.0", "id": rpc_id, "result": result},
                    headers={"X-Request-ID": request_id},
                )

            if method == "tasks/cancel":
                result = await container.a2a_uc.tasks_cancel(ctx, params=params)
                return JSONResponse(
                    {"jsonrpc": "2.0", "id": rpc_id, "result": result},
                    headers={"X-Request-ID": request_id},
                )

            payload = build_jsonrpc_error(
                rpc_id=rpc_id,
                message=f"Método JSON-RPC desconhecido: '{method}'.",
                code="METHOD_NOT_FOUND",
                jsonrpc_code=-32601,
                error_id=new_error_id(),
                request_id=request_id,
            )
            return JSONResponse(payload, status_code=200, headers={"X-Request-ID": request_id})

        except AppError as exc:
            envelope = to_jsonrpc_error(exc, rpc_id=rpc_id, request_id=request_id)
            http_status = exc.status_code if exc.status_code in (401, 403, 429, 503) else 200
            return JSONResponse(envelope, status_code=http_status, headers={"X-Request-ID": request_id})
        except InputError as exc:
            envelope = to_jsonrpc_error(exc, rpc_id=rpc_id, request_id=request_id)
            return JSONResponse(envelope, status_code=200, headers={"X-Request-ID": request_id})

    return router
