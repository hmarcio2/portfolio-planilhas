"""Exceções tipadas e handler global único (REST + A2A JSON-RPC 2.0) com error_id e request_id."""

from __future__ import annotations

import json
import logging
import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .middleware import get_request_id

logger = logging.getLogger("portfolio.sheets.errors")


def new_error_id() -> str:
    return "err_" + secrets.token_hex(6)


class AppError(Exception):
    """Base de erros previstos pela aplicação, traduzidos uma única vez pelo handler global."""

    status_code: int = 500
    code: str = "INTERNAL_ERROR"
    jsonrpc_code: int = -32603
    retryable: bool = False
    where: str = "aplicação"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        jsonrpc_code: int | None = None,
        retryable: bool | None = None,
        headers: dict[str, str] | None = None,
        context: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.public_message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        if jsonrpc_code is not None:
            self.jsonrpc_code = jsonrpc_code
        if retryable is not None:
            self.retryable = retryable
        self.headers = headers or {}
        self.context = context or {}


class UnauthorizedError(AppError):
    status_code = 401
    code = "UNAUTHORIZED"
    jsonrpc_code = -32001
    where = "autenticação (IAM)"


class ForbiddenScopeError(AppError):
    status_code = 403
    code = "FORBIDDEN_SCOPE"
    jsonrpc_code = -32003
    where = "autorização (IAM)"


class InputError(AppError):
    status_code = 422
    code = "INVALID_INPUT"
    jsonrpc_code = -32602
    where = "validação de entrada"


class UploadInvalidError(AppError):
    status_code = 422
    code = "UPLOAD_INVALID"
    jsonrpc_code = -32602
    where = "ingestão DP-01"


class NotFoundError(AppError):
    status_code = 404
    code = "SESSION_NOT_FOUND"
    jsonrpc_code = -32004
    where = "sessão"


class DatasetNotFoundError(NotFoundError):
    status_code = 404
    code = "DATASET_NOT_FOUND"
    jsonrpc_code = -32004
    where = "catálogo / tenancy"


class TaskNotFoundError(NotFoundError):
    status_code = 404
    code = "TASK_NOT_FOUND"
    jsonrpc_code = -32001
    where = "protocolo A2A"


class ConflictError(AppError):
    status_code = 409
    code = "CONFLICT"
    jsonrpc_code = -32009
    where = "regra de negócio"


class TaskNotCancelableError(ConflictError):
    status_code = 409
    code = "TASK_NOT_CANCELABLE"
    jsonrpc_code = -32002
    where = "protocolo A2A"


class RateLimitError(AppError):
    status_code = 429
    code = "RATE_LIMITED"
    jsonrpc_code = -32029
    retryable = True
    where = "rate limit"


class ProjectQuotaExceededError(RateLimitError):
    status_code = 429
    code = "PROJECT_QUOTA_EXCEEDED"
    jsonrpc_code = -32029
    retryable = False
    where = "controle de cotas"


class ServiceUnavailableError(AppError):
    status_code = 503
    code = "CAPACITY_EXCEEDED"
    jsonrpc_code = -32053
    retryable = True
    where = "capacidade"


class InternalError(AppError):
    status_code = 500
    code = "INTERNAL_ERROR"
    jsonrpc_code = -32603
    retryable = False
    where = "falha inesperada"


def build_public_error(
    *,
    message: str,
    code: str,
    error_id: str,
    request_id: str,
    retryable: bool = False,
) -> dict[str, Any]:
    """Contrato JSON público REST: mantém `error` + `code`, `error_id`, `request_id`, `retryable`."""
    return {
        "error": message,
        "code": code,
        "error_id": error_id,
        "request_id": request_id,
        "retryable": retryable,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
    }


def build_jsonrpc_error(
    *,
    rpc_id: str | int | None,
    message: str,
    code: str,
    jsonrpc_code: int,
    error_id: str,
    request_id: str,
    retryable: bool = False,
) -> dict[str, Any]:
    """Envelope JSON-RPC 2.0 padronizado para o endpoint A2A (`POST /a2a`), com `error.data`."""
    return {
        "jsonrpc": "2.0",
        "id": rpc_id,
        "error": {
            "code": jsonrpc_code,
            "message": message,
            "data": {
                "code": code,
                "error_id": error_id,
                "request_id": request_id,
                "retryable": retryable,
                "occurred_at": datetime.now(timezone.utc).isoformat(),
            },
        },
    }


def to_jsonrpc_error(
    exc: AppError,
    *,
    rpc_id: str | int | None,
    request_id: str,
    error_id: str | None = None,
) -> dict[str, Any]:
    """Converte qualquer AppError diretamente no envelope JSON-RPC 2.0 do protocolo A2A."""
    return build_jsonrpc_error(
        rpc_id=rpc_id,
        message=exc.public_message,
        code=exc.code,
        jsonrpc_code=exc.jsonrpc_code,
        error_id=error_id or new_error_id(),
        request_id=request_id,
        retryable=exc.retryable,
    )


def _log_error(
    *,
    error_id: str,
    request_id: str,
    code: str,
    status_code: int,
    request: Request,
    exc: BaseException,
    context: dict[str, Any] | None = None,
) -> None:
    record = {
        "event": "http.error",
        "error_id": error_id,
        "request_id": request_id,
        "code": code,
        "status": status_code,
        "method": request.method,
        "path": request.url.path,
        "error_type": type(exc).__name__,
        "context": context or {},
    }
    if status_code >= 500:
        logger.exception(json.dumps(record, ensure_ascii=False))
    else:
        logger.warning(json.dumps(record, ensure_ascii=False))


def install_error_handlers(app: FastAPI) -> None:
    """Registra o handler único para erros tipados, validação e exceções inesperadas."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        error_id = new_error_id()
        request_id = get_request_id(request)
        _log_error(
            error_id=error_id,
            request_id=request_id,
            code=exc.code,
            status_code=exc.status_code,
            request=request,
            exc=exc,
            context=exc.context,
        )
        payload = build_public_error(
            message=exc.public_message,
            code=exc.code,
            error_id=error_id,
            request_id=request_id,
            retryable=exc.retryable,
        )
        headers = dict(exc.headers)
        headers["X-Request-ID"] = request_id
        return JSONResponse(payload, status_code=exc.status_code, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        error_id = new_error_id()
        request_id = get_request_id(request)
        _log_error(
            error_id=error_id,
            request_id=request_id,
            code="INVALID_INPUT",
            status_code=422,
            request=request,
            exc=exc,
            context={"field_errors": len(exc.errors())},
        )
        payload = build_public_error(
            message="Os dados enviados são inválidos. Revise e tente novamente.",
            code="INVALID_INPUT",
            error_id=error_id,
            request_id=request_id,
            retryable=False,
        )
        return JSONResponse(payload, status_code=422, headers={"X-Request-ID": request_id})

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        error_id = new_error_id()
        request_id = get_request_id(request)
        _log_error(
            error_id=error_id,
            request_id=request_id,
            code="INTERNAL_ERROR",
            status_code=500,
            request=request,
            exc=exc,
        )
        payload = build_public_error(
            message=f"Algo deu errado. Tente novamente e informe o código {error_id} se o problema persistir.",
            code="INTERNAL_ERROR",
            error_id=error_id,
            request_id=request_id,
            retryable=False,
        )
        return JSONResponse(payload, status_code=500, headers={"X-Request-ID": request_id})
