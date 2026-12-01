"""Middleware de correlação ponta a ponta (X-Request-ID) e log estruturado (RNF-08)."""

from __future__ import annotations

import json
import logging
import re
import secrets
import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("portfolio.sheets.http")

_VALID_REQ_ID = re.compile(r"^[A-Za-z0-9._-]{4,64}$")


def _new_request_id() -> str:
    return "req_" + secrets.token_hex(6)


def get_request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    if isinstance(rid, str) and rid:
        return rid
    incoming = (request.headers.get("x-request-id") or "").strip()
    rid = incoming if _VALID_REQ_ID.fullmatch(incoming) else _new_request_id()
    request.state.request_id = rid
    return rid


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Propaga ou gera X-Request-ID em toda requisição e registra resumo estruturado."""

    async def dispatch(self, request: Request, call_next):
        request_id = get_request_id(request)
        started = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        duration_ms = round((time.monotonic() - started) * 1000, 1)
        if request.url.path != "/health":
            logger.info(
                json.dumps(
                    {
                        "event": "http.request",
                        "request_id": request_id,
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "duration_ms": duration_ms,
                    },
                    ensure_ascii=False,
                )
            )
        return response
