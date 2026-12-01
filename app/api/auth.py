"""Dependências FastAPI de autenticação e autorização (X-Admin-Key e X-API-Key com escopos)."""

from __future__ import annotations

import hmac
from collections.abc import Callable

from fastapi import Request

from app.core.errors import ServiceUnavailableError, UnauthorizedError
from app.domain import AuthContext, AuthScope


def _extract_api_key(request: Request) -> str | None:
    direct = request.headers.get("X-API-Key")
    if direct and direct.strip():
        return direct.strip()
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
        if token:
            return token
    return None


def require_admin_key(request: Request) -> None:
    """Valida `X-Admin-Key` em tempo constante contra `AppConfig.admin_api_key`."""
    container = request.app.state.container
    expected = container.config.admin_api_key
    provided = (request.headers.get("X-Admin-Key") or "").strip()
    if not expected or not provided or not hmac.compare_digest(provided, expected):
        raise UnauthorizedError("Credencial administrativa ausente ou inválida.")


def require_project_auth(required_scope: AuthScope | str | None = None) -> Callable:
    """Dependência FastAPI que resolve `AuthContext` exclusivamente a partir da API Key."""

    async def _dependency(request: Request) -> AuthContext:
        container = request.app.state.container
        tenancy_uc = getattr(container, "tenancy_uc", None)
        if tenancy_uc is None:
            raise ServiceUnavailableError(
                "Serviço de multi-tenancy indisponível nesta instância.",
                code="TENANCY_UNAVAILABLE",
                retryable=False,
            )
        raw_key = _extract_api_key(request)
        return await tenancy_uc.authenticate(raw_key, required_scope=required_scope)

    return _dependency
