"""Repositórios de Catálogo de Datasets e Versões (`datasets`, `dataset_versions`)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import selectinload

from .base import new_uuid7
from .models import DatasetModel, DatasetVersionModel
from .session import DatabaseManager


def _serialize_dataset(ds: DatasetModel, versions: list[DatasetVersionModel]) -> dict[str, Any]:
    ordered = sorted(versions, key=lambda v: v.version)
    current = next((v for v in ordered if v.version == ds.current_version), ordered[-1] if ordered else None)
    return {
        "id": ds.id,
        "tenant_id": ds.tenant_id,
        "project_id": ds.project_id,
        "slug": ds.slug,
        "urn": ds.urn,
        "description": ds.description,
        "current_version": ds.current_version,
        "created_at": ds.created_at,
        "expires_at": ds.expires_at,
        "deleted_at": ds.deleted_at,
        "version_id": current.id if current else None,
        "file_sha256": current.file_sha256 if current else None,
        "storage_prefix": current.storage_prefix if current else None,
        "tables_schema": current.tables_schema if current else {"tables": []},
        "size_bytes": current.size_bytes if current else 0,
        "all_storage_prefixes": [v.storage_prefix for v in ordered],
    }


class SqlAlchemyCatalogRepository:
    """Adaptador PostgreSQL do `CatalogRepositoryPort` (sempre filtrado por `project_id`)."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def get_next_version(self, *, project_id: UUID, slug: str) -> tuple[int, dict[str, Any] | None]:
        async with self._db.session() as sess:
            stmt = (
                select(DatasetModel)
                .options(selectinload(DatasetModel.versions))
                .where(
                    DatasetModel.project_id == project_id,
                    DatasetModel.slug == slug,
                    DatasetModel.deleted_at.is_(None),
                )
            )
            ds = (await sess.execute(stmt)).scalar_one_or_none()
            if ds is None:
                return 1, None
            return ds.current_version + 1, _serialize_dataset(ds, list(ds.versions))

    async def upsert_dataset_version(
        self,
        *,
        tenant_id: UUID,
        project_id: UUID,
        slug: str,
        urn: str,
        description: str,
        file_sha256: str,
        storage_prefix: str,
        tables_schema: dict[str, Any],
        size_bytes: int,
        expires_at: datetime | None,
    ) -> dict[str, Any]:
        async with self._db.session() as sess:
            stmt = (
                select(DatasetModel)
                .options(selectinload(DatasetModel.versions))
                .where(
                    DatasetModel.project_id == project_id,
                    DatasetModel.slug == slug,
                    DatasetModel.deleted_at.is_(None),
                )
            )
            ds = (await sess.execute(stmt)).scalar_one_or_none()
            if ds is None:
                ds = DatasetModel(
                    tenant_id=tenant_id,
                    project_id=project_id,
                    slug=slug,
                    urn=urn,
                    description=description,
                    current_version=1,
                    expires_at=expires_at,
                )
                sess.add(ds)
                await sess.flush()
                ver = DatasetVersionModel(
                    dataset_id=ds.id,
                    version=1,
                    file_sha256=file_sha256,
                    storage_prefix=storage_prefix,
                    tables_schema=tables_schema,
                    size_bytes=size_bytes,
                )
                sess.add(ver)
                await sess.commit()
                await sess.refresh(ds)
                await sess.refresh(ver)
                return _serialize_dataset(ds, [ver])

            # Idempotência por SHA-256 na versão atual
            current = next((v for v in ds.versions if v.version == ds.current_version), None)
            if current is not None and current.file_sha256 == file_sha256:
                if description:
                    ds.description = description
                if expires_at is not None:
                    ds.expires_at = expires_at
                await sess.commit()
                return _serialize_dataset(ds, list(ds.versions))

            next_ver = ds.current_version + 1
            ds.current_version = next_ver
            if description:
                ds.description = description
            ds.expires_at = expires_at
            ver = DatasetVersionModel(
                dataset_id=ds.id,
                version=next_ver,
                file_sha256=file_sha256,
                storage_prefix=storage_prefix,
                tables_schema=tables_schema,
                size_bytes=size_bytes,
            )
            sess.add(ver)
            await sess.commit()
            await sess.refresh(ds)
            await sess.refresh(ver)
            return _serialize_dataset(ds, [*list(ds.versions), ver])

    async def list_datasets(
        self,
        *,
        project_id: UUID,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        async with self._db.session() as sess:
            count_stmt = select(func.count(DatasetModel.id)).where(
                DatasetModel.project_id == project_id,
                DatasetModel.deleted_at.is_(None),
            )
            total = int((await sess.execute(count_stmt)).scalar_one())
            stmt = (
                select(DatasetModel)
                .options(selectinload(DatasetModel.versions))
                .where(
                    DatasetModel.project_id == project_id,
                    DatasetModel.deleted_at.is_(None),
                )
                .order_by(DatasetModel.created_at.desc())
                .offset((page - 1) * size)
                .limit(size)
            )
            rows = (await sess.execute(stmt)).scalars().all()
            return [_serialize_dataset(ds, list(ds.versions)) for ds in rows], total

    async def get_dataset(self, *, project_id: UUID, dataset_id: UUID) -> dict[str, Any] | None:
        async with self._db.session() as sess:
            stmt = (
                select(DatasetModel)
                .options(selectinload(DatasetModel.versions))
                .where(
                    DatasetModel.id == dataset_id,
                    DatasetModel.project_id == project_id,
                    DatasetModel.deleted_at.is_(None),
                )
            )
            ds = (await sess.execute(stmt)).scalar_one_or_none()
            if ds is None:
                return None
            return _serialize_dataset(ds, list(ds.versions))

    async def get_dataset_by_urn(self, *, project_id: UUID, urn: str) -> dict[str, Any] | None:
        async with self._db.session() as sess:
            stmt = (
                select(DatasetModel)
                .options(selectinload(DatasetModel.versions))
                .where(
                    DatasetModel.urn == urn,
                    DatasetModel.project_id == project_id,
                    DatasetModel.deleted_at.is_(None),
                )
            )
            ds = (await sess.execute(stmt)).scalar_one_or_none()
            if ds is None:
                return None
            return _serialize_dataset(ds, list(ds.versions))

    async def soft_delete_dataset(self, *, project_id: UUID, dataset_id: UUID) -> dict[str, Any] | None:
        async with self._db.session() as sess:
            stmt = (
                select(DatasetModel)
                .options(selectinload(DatasetModel.versions))
                .where(
                    DatasetModel.id == dataset_id,
                    DatasetModel.project_id == project_id,
                    DatasetModel.deleted_at.is_(None),
                )
            )
            ds = (await sess.execute(stmt)).scalar_one_or_none()
            if ds is None:
                return None
            ds.deleted_at = datetime.now(timezone.utc)
            await sess.commit()
            return _serialize_dataset(ds, list(ds.versions))

    async def hard_delete_dataset(self, *, project_id: UUID, dataset_id: UUID) -> bool:
        async with self._db.session() as sess:
            stmt = delete(DatasetModel).where(
                DatasetModel.id == dataset_id,
                DatasetModel.project_id == project_id,
            )
            res = await sess.execute(stmt)
            await sess.commit()
            return (res.rowcount or 0) > 0

    async def list_expired_or_deleted(self, *, now: datetime) -> list[dict[str, Any]]:
        async with self._db.session() as sess:
            stmt = (
                select(DatasetModel)
                .options(selectinload(DatasetModel.versions))
                .where(
                    or_(
                        DatasetModel.deleted_at.is_not(None),
                        DatasetModel.expires_at <= now,
                    )
                )
            )
            rows = (await sess.execute(stmt)).scalars().all()
            return [_serialize_dataset(ds, list(ds.versions)) for ds in rows]


class InMemoryCatalogRepository:
    """Adaptador em memória do `CatalogRepositoryPort` para testes unitários rápidos."""

    def __init__(self) -> None:
        self.datasets: dict[UUID, dict[str, Any]] = {}
        self.versions: dict[UUID, list[dict[str, Any]]] = {}

    def _serialize(self, ds: dict[str, Any]) -> dict[str, Any]:
        vers = sorted(self.versions.get(ds["id"], []), key=lambda v: v["version"])
        current = next((v for v in vers if v["version"] == ds["current_version"]), vers[-1] if vers else None)
        return {
            **ds,
            "version_id": current["id"] if current else None,
            "file_sha256": current["file_sha256"] if current else None,
            "storage_prefix": current["storage_prefix"] if current else None,
            "tables_schema": current["tables_schema"] if current else {"tables": []},
            "size_bytes": current["size_bytes"] if current else 0,
            "all_storage_prefixes": [v["storage_prefix"] for v in vers],
        }

    async def get_next_version(self, *, project_id: UUID, slug: str) -> tuple[int, dict[str, Any] | None]:
        for ds in self.datasets.values():
            if ds["project_id"] == project_id and ds["slug"] == slug and ds["deleted_at"] is None:
                return ds["current_version"] + 1, self._serialize(ds)
        return 1, None

    async def upsert_dataset_version(
        self,
        *,
        tenant_id: UUID,
        project_id: UUID,
        slug: str,
        urn: str,
        description: str,
        file_sha256: str,
        storage_prefix: str,
        tables_schema: dict[str, Any],
        size_bytes: int,
        expires_at: datetime | None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        existing = next(
            (
                ds
                for ds in self.datasets.values()
                if ds["project_id"] == project_id and ds["slug"] == slug and ds["deleted_at"] is None
            ),
            None,
        )
        if existing is None:
            did = new_uuid7()
            ds = {
                "id": did,
                "tenant_id": tenant_id,
                "project_id": project_id,
                "slug": slug,
                "urn": urn,
                "description": description,
                "current_version": 1,
                "created_at": now,
                "expires_at": expires_at,
                "deleted_at": None,
            }
            ver = {
                "id": new_uuid7(),
                "dataset_id": did,
                "version": 1,
                "file_sha256": file_sha256,
                "storage_prefix": storage_prefix,
                "tables_schema": tables_schema,
                "size_bytes": size_bytes,
                "created_at": now,
            }
            self.datasets[did] = ds
            self.versions[did] = [ver]
            return self._serialize(ds)

        vers = self.versions[existing["id"]]
        current = next((v for v in vers if v["version"] == existing["current_version"]), None)
        if current is not None and current["file_sha256"] == file_sha256:
            if description:
                existing["description"] = description
            if expires_at is not None:
                existing["expires_at"] = expires_at
            return self._serialize(existing)

        next_ver = existing["current_version"] + 1
        existing["current_version"] = next_ver
        if description:
            existing["description"] = description
        existing["expires_at"] = expires_at
        vers.append(
            {
                "id": new_uuid7(),
                "dataset_id": existing["id"],
                "version": next_ver,
                "file_sha256": file_sha256,
                "storage_prefix": storage_prefix,
                "tables_schema": tables_schema,
                "size_bytes": size_bytes,
                "created_at": now,
            }
        )
        return self._serialize(existing)

    async def list_datasets(
        self,
        *,
        project_id: UUID,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        active = [
            ds
            for ds in self.datasets.values()
            if ds["project_id"] == project_id and ds["deleted_at"] is None
        ]
        active.sort(key=lambda d: d["created_at"], reverse=True)
        total = len(active)
        slice_items = active[(page - 1) * size : page * size]
        return [self._serialize(ds) for ds in slice_items], total

    async def get_dataset(self, *, project_id: UUID, dataset_id: UUID) -> dict[str, Any] | None:
        ds = self.datasets.get(dataset_id)
        if ds is None or ds["project_id"] != project_id or ds["deleted_at"] is not None:
            return None
        return self._serialize(ds)

    async def get_dataset_by_urn(self, *, project_id: UUID, urn: str) -> dict[str, Any] | None:
        for ds in self.datasets.values():
            if ds["project_id"] == project_id and ds["urn"] == urn and ds["deleted_at"] is None:
                return self._serialize(ds)
        return None

    async def soft_delete_dataset(self, *, project_id: UUID, dataset_id: UUID) -> dict[str, Any] | None:
        ds = self.datasets.get(dataset_id)
        if ds is None or ds["project_id"] != project_id or ds["deleted_at"] is not None:
            return None
        ds["deleted_at"] = datetime.now(timezone.utc)
        return self._serialize(ds)

    async def hard_delete_dataset(self, *, project_id: UUID, dataset_id: UUID) -> bool:
        ds = self.datasets.get(dataset_id)
        if ds is None or ds["project_id"] != project_id:
            return False
        self.datasets.pop(dataset_id, None)
        self.versions.pop(dataset_id, None)
        return True

    async def list_expired_or_deleted(self, *, now: datetime) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for ds in self.datasets.values():
            if ds["deleted_at"] is not None or (ds["expires_at"] is not None and ds["expires_at"] <= now):
                out.append(self._serialize(ds))
        return out
