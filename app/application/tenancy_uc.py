"""Casos de uso de Multi-Tenancy, IAM (API Keys SHA-256) e Cotas Diárias (RF-01, RN-01, RN-06)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Sequence
from uuid import UUID

from app.core.errors import (
    ForbiddenScopeError,
    InputError,
    NotFoundError,
    ProjectQuotaExceededError,
    UnauthorizedError,
)
from app.domain import ALL_SCOPES, AuthContext, AuthScope, TenancyRepositoryPort, validate_slug

KEY_PREFIX_TAG = "shk_live_"


def hash_api_key(raw_key: str) -> str:
    """Calcula hash SHA-256 hex da API Key (nunca armazenamos o segredo em texto claro)."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    """Gera `(secret_plaintext, key_prefix, key_hash)` criptograficamente seguro."""
    token = secrets.token_urlsafe(32)
    secret = f"{KEY_PREFIX_TAG}{token}"
    prefix = secret[:16]
    return secret, prefix, hash_api_key(secret)


def utc_day_start(now: datetime | None = None) -> datetime:
    ref = now or datetime.now(timezone.utc)
    return datetime(ref.year, ref.month, ref.day, tzinfo=timezone.utc)


class TenancyUseCase:
    """Orquestra tenants, projetos, emissão/revogação de API Keys e cotas diárias."""

    def __init__(self, repo: TenancyRepositoryPort) -> None:
        self._repo = repo

    async def create_tenant(self, *, slug: str, name: str) -> dict[str, Any]:
        try:
            clean_slug = validate_slug(slug, field="slug")
        except ValueError as exc:
            raise InputError(str(exc)) from exc
        clean_name = name.strip()
        if not clean_name:
            raise InputError("O nome do tenant não pode ser vazio.")
        return await self._repo.create_tenant(slug=clean_slug, name=clean_name)

    async def create_project(
        self,
        *,
        tenant_id: UUID,
        slug: str,
        name: str,
        daily_query_limit: int = 500,
        retention_days: int = 30,
    ) -> dict[str, Any]:
        try:
            clean_slug = validate_slug(slug, field="slug")
        except ValueError as exc:
            raise InputError(str(exc)) from exc
        clean_name = name.strip()
        if not clean_name:
            raise InputError("O nome do projeto não pode ser vazio.")
        if daily_query_limit < 1 or daily_query_limit > 100_000:
            raise InputError("daily_query_limit deve estar entre 1 e 100000.")
        if retention_days < 1 or retention_days > 3650:
            raise InputError("retention_days deve estar entre 1 e 3650.")
        return await self._repo.create_project(
            tenant_id=tenant_id,
            slug=clean_slug,
            name=clean_name,
            daily_query_limit=daily_query_limit,
            retention_days=retention_days,
        )

    async def issue_api_key(
        self,
        *,
        project_id: UUID,
        name: str,
        scopes: Sequence[str],
    ) -> dict[str, Any]:
        clean_scopes = sorted({s.strip() for s in scopes if s and s.strip()})
        if not clean_scopes:
            raise InputError("Informe ao menos um escopo para a API Key.")
        invalid = set(clean_scopes) - ALL_SCOPES
        if invalid:
            raise InputError(f"Escopos inválidos: {sorted(invalid)}. Válidos: {sorted(ALL_SCOPES)}.")
        secret, prefix, key_hash = generate_api_key()
        created = await self._repo.create_api_key(
            project_id=project_id,
            name=(name or "").strip() or "api-key",
            key_prefix=prefix,
            key_hash=key_hash,
            scopes=clean_scopes,
        )
        # Retorna o segredo UMA única vez na criação.
        return {
            "key_id": str(created["id"]),
            "project_id": str(created["project_id"]),
            "name": created["name"],
            "prefix": created["key_prefix"],
            "scopes": list(created["scopes"]),
            "secret": secret,
        }

    async def revoke_api_key(self, *, key_id: UUID) -> dict[str, Any]:
        revoked = await self._repo.revoke_api_key(key_id=key_id)
        if not revoked:
            raise NotFoundError("API Key não encontrada.", code="API_KEY_NOT_FOUND")
        return {"revoked": True, "key_id": str(key_id)}

    async def authenticate(
        self,
        raw_key: str | None,
        *,
        required_scope: str | AuthScope | None = None,
    ) -> AuthContext:
        if not raw_key or not raw_key.strip():
            raise UnauthorizedError("Credencial ausente, inválida ou revogada.")
        record = await self._repo.lookup_active_key(key_hash=hash_api_key(raw_key.strip()))
        if record is None:
            raise UnauthorizedError("Credencial ausente, inválida ou revogada.")
        ctx = AuthContext(
            tenant_id=record["tenant_id"],
            tenant_slug=record["tenant_slug"],
            project_id=record["project_id"],
            project_slug=record["project_slug"],
            key_id=record["key_id"],
            scopes=frozenset(record["scopes"]),
            daily_query_limit=int(record["daily_query_limit"]),
            retention_days=int(record["retention_days"]),
        )
        if required_scope is not None and not ctx.has_scope(required_scope):
            expected = required_scope.value if isinstance(required_scope, AuthScope) else required_scope
            raise ForbiddenScopeError(
                f"A API Key não possui o escopo necessário ('{expected}') para esta operação."
            )
        return ctx

    async def assert_quota_available(self, ctx: AuthContext, *, now: datetime | None = None) -> int:
        """Verifica se o projeto ainda tem cota diária disponível; lança 429 se excedido."""
        used = await self._repo.count_daily_queries(project_id=ctx.project_id, since=utc_day_start(now))
        if used >= ctx.daily_query_limit:
            raise ProjectQuotaExceededError(
                f"A cota diária de consultas ({ctx.daily_query_limit}) deste projeto foi atingida."
            )
        return used

    async def record_usage(
        self,
        *,
        project_id: UUID,
        channel: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cost_usd: Decimal = Decimal("0"),
    ) -> None:
        await self._repo.record_usage(
            project_id=project_id,
            channel=channel,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost_usd,
        )

    async def bootstrap(
        self,
        *,
        tenant_slug: str = "dev",
        tenant_name: str = "Ambiente Local",
        project_slug: str = "default",
        project_name: str = "Projeto Padrão",
        key_name: str = "bootstrap-cli",
        daily_query_limit: int = 500,
        retention_days: int = 30,
    ) -> dict[str, Any]:
        """Provisiona tenant + projeto (idempotente) e emite uma API Key completa para desenvolvimento."""
        clean_tenant = validate_slug(tenant_slug, field="tenant_slug")
        clean_project = validate_slug(project_slug, field="project_slug")

        get_tenant_by_slug = getattr(self._repo, "get_tenant_by_slug", None)
        tenant = await get_tenant_by_slug(slug=clean_tenant) if callable(get_tenant_by_slug) else None
        if tenant is None:
            tenant = await self.create_tenant(slug=clean_tenant, name=tenant_name)

        get_project_by_slug = getattr(self._repo, "get_project_by_slug", None)
        project = (
            await get_project_by_slug(tenant_id=tenant["id"], slug=clean_project)
            if callable(get_project_by_slug)
            else None
        )
        if project is None:
            project = await self.create_project(
                tenant_id=tenant["id"],
                slug=clean_project,
                name=project_name,
                daily_query_limit=daily_query_limit,
                retention_days=retention_days,
            )

        key = await self.issue_api_key(
            project_id=project["id"],
            name=key_name,
            scopes=sorted(ALL_SCOPES),
        )
        return {
            "tenant": {"id": str(tenant["id"]), "slug": tenant["slug"], "name": tenant["name"]},
            "project": {
                "id": str(project["id"]),
                "slug": project["slug"],
                "name": project["name"],
                "daily_query_limit": project["daily_query_limit"],
                "retention_days": project["retention_days"],
            },
            "api_key": key,
        }
