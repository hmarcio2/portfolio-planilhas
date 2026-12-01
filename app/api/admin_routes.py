"""Rotas administrativas (`/api/v1/admin/*`) e introspecção de credencial (`/api/v1/auth/me`)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.core.errors import ServiceUnavailableError
from app.domain import AuthContext

from .auth import require_admin_key, require_project_auth
from .dependencies import AppContainer


class CreateTenantRequest(BaseModel):
    slug: str = Field(min_length=1, max_length=63)
    name: str = Field(min_length=1, max_length=120)


class CreateProjectRequest(BaseModel):
    slug: str = Field(min_length=1, max_length=63)
    name: str = Field(min_length=1, max_length=120)
    daily_query_limit: int = Field(default=500, ge=1, le=100_000)
    retention_days: int = Field(default=30, ge=1, le=3650)


class CreateApiKeyRequest(BaseModel):
    name: str = Field(default="api-key", min_length=1, max_length=120)
    scopes: list[str] = Field(min_length=1)


def build_admin_router(container: AppContainer) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["admin", "auth"])

    def _uc():
        if container.tenancy_uc is None:
            raise ServiceUnavailableError(
                "Multi-tenancy não está habilitado nesta instância.",
                code="TENANCY_UNAVAILABLE",
                retryable=False,
            )
        return container.tenancy_uc

    @router.post(
        "/admin/tenants",
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_admin_key)],
    )
    async def create_tenant(body: CreateTenantRequest):
        created = await _uc().create_tenant(slug=body.slug, name=body.name)
        return {
            "id": str(created["id"]),
            "slug": created["slug"],
            "name": created["name"],
            "created_at": created["created_at"].isoformat(),
        }

    @router.post(
        "/admin/tenants/{tid}/projects",
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_admin_key)],
    )
    async def create_project(tid: UUID, body: CreateProjectRequest):
        created = await _uc().create_project(
            tenant_id=tid,
            slug=body.slug,
            name=body.name,
            daily_query_limit=body.daily_query_limit,
            retention_days=body.retention_days,
        )
        return {
            "id": str(created["id"]),
            "tenant_id": str(created["tenant_id"]),
            "slug": created["slug"],
            "name": created["name"],
            "daily_query_limit": created["daily_query_limit"],
            "retention_days": created["retention_days"],
            "created_at": created["created_at"].isoformat(),
        }

    @router.post(
        "/admin/projects/{pid}/keys",
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_admin_key)],
    )
    async def issue_api_key(pid: UUID, body: CreateApiKeyRequest):
        return await _uc().issue_api_key(project_id=pid, name=body.name, scopes=body.scopes)

    @router.delete(
        "/admin/keys/{kid}",
        dependencies=[Depends(require_admin_key)],
    )
    async def revoke_api_key(kid: UUID):
        return await _uc().revoke_api_key(key_id=kid)

    @router.get("/auth/me")
    async def auth_me(ctx: AuthContext = Depends(require_project_auth())):
        return {
            "tenant_id": str(ctx.tenant_id),
            "tenant_slug": ctx.tenant_slug,
            "project_id": str(ctx.project_id),
            "project_slug": ctx.project_slug,
            "key_id": str(ctx.key_id),
            "scopes": sorted(ctx.scopes),
            "daily_query_limit": ctx.daily_query_limit,
            "retention_days": ctx.retention_days,
        }

    return router
