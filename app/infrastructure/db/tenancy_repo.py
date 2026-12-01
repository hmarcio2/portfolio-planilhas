"""Repositórios de Multi-Tenancy & IAM (PostgreSQL/SQLAlchemy async e In-Memory para testes)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Sequence
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.core.errors import ConflictError, NotFoundError

from .base import new_uuid7
from .models import ApiKeyModel, ProjectModel, TenantModel, UsageEventModel
from .session import DatabaseManager


class SqlAlchemyTenancyRepository:
    """Adaptador PostgreSQL do `TenancyRepositoryPort` (isolado por project_id)."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def create_tenant(self, *, slug: str, name: str) -> dict[str, Any]:
        async with self._db.session() as sess:
            model = TenantModel(slug=slug, name=name)
            sess.add(model)
            try:
                await sess.commit()
            except IntegrityError as exc:
                await sess.rollback()
                raise ConflictError(f"Tenant com slug '{slug}' já existe.") from exc
            await sess.refresh(model)
            return {
                "id": model.id,
                "slug": model.slug,
                "name": model.name,
                "created_at": model.created_at,
            }

    async def get_tenant_by_slug(self, *, slug: str) -> dict[str, Any] | None:
        async with self._db.session() as sess:
            stmt = select(TenantModel).where(
                TenantModel.slug == slug,
                TenantModel.deleted_at.is_(None),
            )
            model = (await sess.execute(stmt)).scalar_one_or_none()
            if model is None:
                return None
            return {
                "id": model.id,
                "slug": model.slug,
                "name": model.name,
                "created_at": model.created_at,
            }

    async def create_project(
        self,
        *,
        tenant_id: UUID,
        slug: str,
        name: str,
        daily_query_limit: int = 500,
        retention_days: int = 30,
    ) -> dict[str, Any]:
        async with self._db.session() as sess:
            tenant = (
                await sess.execute(
                    select(TenantModel).where(
                        TenantModel.id == tenant_id,
                        TenantModel.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            if tenant is None:
                raise NotFoundError("Tenant não encontrado.", code="TENANT_NOT_FOUND")
            model = ProjectModel(
                tenant_id=tenant_id,
                slug=slug,
                name=name,
                daily_query_limit=daily_query_limit,
                retention_days=retention_days,
            )
            sess.add(model)
            try:
                await sess.commit()
            except IntegrityError as exc:
                await sess.rollback()
                raise ConflictError(f"Projeto com slug '{slug}' já existe neste tenant.") from exc
            await sess.refresh(model)
            return {
                "id": model.id,
                "tenant_id": model.tenant_id,
                "slug": model.slug,
                "name": model.name,
                "daily_query_limit": model.daily_query_limit,
                "retention_days": model.retention_days,
                "created_at": model.created_at,
            }

    async def get_project_by_slug(self, *, tenant_id: UUID, slug: str) -> dict[str, Any] | None:
        async with self._db.session() as sess:
            stmt = select(ProjectModel).where(
                ProjectModel.tenant_id == tenant_id,
                ProjectModel.slug == slug,
                ProjectModel.deleted_at.is_(None),
            )
            model = (await sess.execute(stmt)).scalar_one_or_none()
            if model is None:
                return None
            return {
                "id": model.id,
                "tenant_id": model.tenant_id,
                "slug": model.slug,
                "name": model.name,
                "daily_query_limit": model.daily_query_limit,
                "retention_days": model.retention_days,
                "created_at": model.created_at,
            }

    async def create_api_key(
        self,
        *,
        project_id: UUID,
        name: str,
        key_prefix: str,
        key_hash: str,
        scopes: Sequence[str],
    ) -> dict[str, Any]:
        async with self._db.session() as sess:
            project = (
                await sess.execute(
                    select(ProjectModel).where(
                        ProjectModel.id == project_id,
                        ProjectModel.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            if project is None:
                raise NotFoundError("Projeto não encontrado.", code="PROJECT_NOT_FOUND")
            model = ApiKeyModel(
                project_id=project_id,
                name=name,
                key_prefix=key_prefix,
                key_hash=key_hash,
                scopes=list(scopes),
            )
            sess.add(model)
            try:
                await sess.commit()
            except IntegrityError as exc:
                await sess.rollback()
                raise ConflictError("Falha ao emitir API Key (colisão de hash).") from exc
            await sess.refresh(model)
            return {
                "id": model.id,
                "project_id": model.project_id,
                "name": model.name,
                "key_prefix": model.key_prefix,
                "scopes": list(model.scopes),
                "created_at": model.created_at,
            }

    async def revoke_api_key(self, *, key_id: UUID) -> bool:
        async with self._db.session() as sess:
            stmt = (
                update(ApiKeyModel)
                .where(ApiKeyModel.id == key_id)
                .values(revoked_at=datetime.now(timezone.utc))
                .returning(ApiKeyModel.id)
            )
            res = await sess.execute(stmt)
            await sess.commit()
            return res.scalar_one_or_none() is not None

    async def lookup_active_key(self, *, key_hash: str) -> dict[str, Any] | None:
        async with self._db.session() as sess:
            stmt = (
                select(ApiKeyModel, ProjectModel, TenantModel)
                .join(ProjectModel, ApiKeyModel.project_id == ProjectModel.id)
                .join(TenantModel, ProjectModel.tenant_id == TenantModel.id)
                .where(
                    ApiKeyModel.key_hash == key_hash,
                    ApiKeyModel.revoked_at.is_(None),
                    ProjectModel.deleted_at.is_(None),
                    TenantModel.deleted_at.is_(None),
                )
            )
            row = (await sess.execute(stmt)).first()
            if row is None:
                return None
            key_m, proj_m, tenant_m = row
            key_m.last_used_at = datetime.now(timezone.utc)
            await sess.commit()
            return {
                "key_id": key_m.id,
                "project_id": proj_m.id,
                "project_slug": proj_m.slug,
                "tenant_id": tenant_m.id,
                "tenant_slug": tenant_m.slug,
                "scopes": list(key_m.scopes),
                "daily_query_limit": proj_m.daily_query_limit,
                "retention_days": proj_m.retention_days,
            }

    async def record_usage(
        self,
        *,
        project_id: UUID,
        channel: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cost_usd: Decimal = Decimal("0"),
    ) -> None:
        async with self._db.session() as sess:
            sess.add(
                UsageEventModel(
                    project_id=project_id,
                    channel=channel,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_usd=cost_usd,
                )
            )
            await sess.commit()

    async def count_daily_queries(self, *, project_id: UUID, since: datetime) -> int:
        async with self._db.session() as sess:
            stmt = select(func.count(UsageEventModel.id)).where(
                UsageEventModel.project_id == project_id,
                UsageEventModel.occurred_at >= since,
            )
            return int((await sess.execute(stmt)).scalar_one())


class InMemoryTenancyRepository:
    """Adaptador em memória do `TenancyRepositoryPort` para testes unitários rápidos e determinísticos."""

    def __init__(self) -> None:
        self.tenants: dict[UUID, dict[str, Any]] = {}
        self.projects: dict[UUID, dict[str, Any]] = {}
        self.api_keys: dict[UUID, dict[str, Any]] = {}
        self.usage_events: list[dict[str, Any]] = []

    async def create_tenant(self, *, slug: str, name: str) -> dict[str, Any]:
        for existing in self.tenants.values():
            if existing["slug"] == slug and existing["deleted_at"] is None:
                raise ConflictError(f"Tenant com slug '{slug}' já existe.")
        now = datetime.now(timezone.utc)
        rec = {"id": new_uuid7(), "slug": slug, "name": name, "created_at": now, "deleted_at": None}
        self.tenants[rec["id"]] = rec
        return dict(rec)

    async def get_tenant_by_slug(self, *, slug: str) -> dict[str, Any] | None:
        for existing in self.tenants.values():
            if existing["slug"] == slug and existing["deleted_at"] is None:
                return dict(existing)
        return None

    async def create_project(
        self,
        *,
        tenant_id: UUID,
        slug: str,
        name: str,
        daily_query_limit: int = 500,
        retention_days: int = 30,
    ) -> dict[str, Any]:
        tenant = self.tenants.get(tenant_id)
        if tenant is None or tenant["deleted_at"] is not None:
            raise NotFoundError("Tenant não encontrado.", code="TENANT_NOT_FOUND")
        for existing in self.projects.values():
            if (
                existing["tenant_id"] == tenant_id
                and existing["slug"] == slug
                and existing["deleted_at"] is None
            ):
                raise ConflictError(f"Projeto com slug '{slug}' já existe neste tenant.")
        now = datetime.now(timezone.utc)
        rec = {
            "id": new_uuid7(),
            "tenant_id": tenant_id,
            "slug": slug,
            "name": name,
            "daily_query_limit": daily_query_limit,
            "retention_days": retention_days,
            "created_at": now,
            "deleted_at": None,
        }
        self.projects[rec["id"]] = rec
        return dict(rec)

    async def get_project_by_slug(self, *, tenant_id: UUID, slug: str) -> dict[str, Any] | None:
        for existing in self.projects.values():
            if (
                existing["tenant_id"] == tenant_id
                and existing["slug"] == slug
                and existing["deleted_at"] is None
            ):
                return dict(existing)
        return None

    async def create_api_key(
        self,
        *,
        project_id: UUID,
        name: str,
        key_prefix: str,
        key_hash: str,
        scopes: Sequence[str],
    ) -> dict[str, Any]:
        proj = self.projects.get(project_id)
        if proj is None or proj["deleted_at"] is not None:
            raise NotFoundError("Projeto não encontrado.", code="PROJECT_NOT_FOUND")
        for existing in self.api_keys.values():
            if existing["key_hash"] == key_hash:
                raise ConflictError("Colisão de hash de API Key.")
        now = datetime.now(timezone.utc)
        rec = {
            "id": new_uuid7(),
            "project_id": project_id,
            "name": name,
            "key_prefix": key_prefix,
            "key_hash": key_hash,
            "scopes": list(scopes),
            "created_at": now,
            "last_used_at": None,
            "revoked_at": None,
        }
        self.api_keys[rec["id"]] = rec
        return dict(rec)

    async def revoke_api_key(self, *, key_id: UUID) -> bool:
        rec = self.api_keys.get(key_id)
        if rec is None:
            return False
        rec["revoked_at"] = datetime.now(timezone.utc)
        return True

    async def lookup_active_key(self, *, key_hash: str) -> dict[str, Any] | None:
        for rec in self.api_keys.values():
            if rec["key_hash"] != key_hash or rec["revoked_at"] is not None:
                continue
            proj = self.projects.get(rec["project_id"])
            if proj is None or proj["deleted_at"] is not None:
                continue
            tenant = self.tenants.get(proj["tenant_id"])
            if tenant is None or tenant["deleted_at"] is not None:
                continue
            rec["last_used_at"] = datetime.now(timezone.utc)
            return {
                "key_id": rec["id"],
                "project_id": proj["id"],
                "project_slug": proj["slug"],
                "tenant_id": tenant["id"],
                "tenant_slug": tenant["slug"],
                "scopes": list(rec["scopes"]),
                "daily_query_limit": proj["daily_query_limit"],
                "retention_days": proj["retention_days"],
            }
        return None

    async def record_usage(
        self,
        *,
        project_id: UUID,
        channel: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cost_usd: Decimal = Decimal("0"),
    ) -> None:
        self.usage_events.append(
            {
                "id": len(self.usage_events) + 1,
                "project_id": project_id,
                "channel": channel,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost_usd": cost_usd,
                "occurred_at": datetime.now(timezone.utc),
            }
        )

    async def count_daily_queries(self, *, project_id: UUID, since: datetime) -> int:
        return sum(
            1
            for ev in self.usage_events
            if ev["project_id"] == project_id and ev["occurred_at"] >= since
        )
