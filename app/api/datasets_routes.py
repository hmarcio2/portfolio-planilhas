"""Rotas REST do catálogo de datasets (`/api/v1/datasets`, DP-01, DP-02 e DP-03)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status

from app.core.errors import ServiceUnavailableError
from app.domain import AuthContext, AuthScope

from .auth import require_project_auth
from .dependencies import AppContainer


def build_datasets_router(container: AppContainer) -> APIRouter:
    router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])

    def _uc():
        if container.ingestion_uc is None:
            raise ServiceUnavailableError(
                "Serviço de catálogo de datasets indisponível nesta instância.",
                code="CATALOG_UNAVAILABLE",
                retryable=False,
            )
        return container.ingestion_uc

    @router.post("", status_code=status.HTTP_201_CREATED)
    async def upload_dataset(
        ctx: AuthContext = Depends(require_project_auth(AuthScope.DATASETS_WRITE)),
        file: UploadFile = File(...),
        slug: str = Form(...),
        description: str = Form(""),
        retention_days: int | None = Form(None),
    ):
        max_bytes = int(container.config.auth_max_mb * 1024 * 1024)
        data = await file.read(max_bytes + 1)
        return await _uc().ingest_dataset(
            ctx,
            filename=file.filename or f"{slug}.csv",
            data=data,
            slug=slug,
            description=description,
            retention_days=retention_days,
        )

    @router.get("")
    async def list_datasets(
        ctx: AuthContext = Depends(require_project_auth(AuthScope.DATASETS_READ)),
        page: int = Query(1, ge=1),
        size: int = Query(20, ge=1, le=100),
        q: str | None = Query(None, max_length=500),
    ):
        return await _uc().list_datasets(ctx, page=page, size=size, q=q)

    @router.get("/{did}/schema")
    async def get_dataset_schema(
        did: UUID,
        ctx: AuthContext = Depends(require_project_auth(AuthScope.DATASETS_READ)),
    ):
        return await _uc().get_schema(ctx, dataset_id=did)

    @router.delete("/{did}")
    async def delete_dataset(
        did: UUID,
        purge: bool = Query(False),
        ctx: AuthContext = Depends(require_project_auth(AuthScope.DATASETS_WRITE)),
    ):
        return await _uc().delete_dataset(ctx, dataset_id=did, purge=purge)

    return router
