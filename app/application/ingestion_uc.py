"""Casos de uso de Ingestão (DP-01), Indexação Semântica pgvector (DP-02) e Expurgo LGPD (DP-03)."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any, Sequence
from uuid import UUID

from app.core.errors import DatasetNotFoundError, InputError, UploadInvalidError
from app.domain import (
    AuthContext,
    CatalogRepositoryPort,
    ColumnInfo,
    DatasetMount,
    DatasetURN,
    EmbeddingPort,
    Limits,
    StoragePort,
    TableInfo,
    UploadError,
    VectorCatalogPort,
    validate_slug,
)

SpreadsheetConverter = Callable[[str, bytes, Limits], tuple[dict[str, bytes], list[TableInfo]]]


def build_schema_summary(
    *,
    slug: str,
    urn: str,
    description: str,
    tables: Sequence[TableInfo],
) -> str:
    """Constrói texto de metadados para embedding (DP-02) sem nunca incluir valores de células (LGPD)."""
    parts = [f"dataset: {slug}", f"urn: {urn}"]
    if description.strip():
        parts.append(f"descricao: {description.strip()}")
    for t in tables:
        cols = ", ".join(f"{c.name} ({c.type})" for c in t.columns)
        parts.append(f"tabela {t.name} ({t.rows} linhas): {cols}")
    return "\n".join(parts)


def tables_from_schema_json(tables_schema: dict[str, Any]) -> tuple[TableInfo, ...]:
    out: list[TableInfo] = []
    for raw in tables_schema.get("tables", []):
        cols = tuple(ColumnInfo(name=c["name"], type=c["type"]) for c in raw.get("columns", []))
        out.append(TableInfo(name=raw["name"], rows=int(raw.get("rows", 0)), columns=cols))
    return tuple(out)


class IngestionUseCase:
    """Orquestra DP-01 (Parquet versionado), DP-02 (pgvector) e DP-03 (soft-delete + expurgo físico)."""

    def __init__(
        self,
        *,
        catalog: CatalogRepositoryPort,
        vectors: VectorCatalogPort,
        storage: StoragePort,
        embeddings: EmbeddingPort,
        converter: SpreadsheetConverter,
        auth_limits: Limits,
    ) -> None:
        self._catalog = catalog
        self._vectors = vectors
        self._storage = storage
        self._embeddings = embeddings
        self._converter = converter
        self._limits = auth_limits

    async def ingest_dataset(
        self,
        ctx: AuthContext,
        *,
        filename: str,
        data: bytes,
        slug: str,
        description: str = "",
        retention_days: int | None = None,
    ) -> dict[str, Any]:
        try:
            clean_slug = validate_slug(slug, field="slug")
        except ValueError as exc:
            raise InputError(str(exc)) from exc

        urn = DatasetURN(ctx.tenant_slug, ctx.project_slug, clean_slug)
        file_sha256 = hashlib.sha256(data).hexdigest()

        get_next_version = getattr(self._catalog, "get_next_version", None)
        next_version = 1
        existing: dict[str, Any] | None = None
        if callable(get_next_version):
            next_version, existing = await get_next_version(project_id=ctx.project_id, slug=clean_slug)

        # Idempotência por SHA-256: se o arquivo idêntico já é a versão atual, evita reescrever Parquets
        if existing is not None and existing.get("file_sha256") == file_sha256:
            return {
                "dataset_id": str(existing["id"]),
                "urn": existing["urn"],
                "slug": existing["slug"],
                "version": existing["current_version"],
                "description": existing["description"],
                "size_bytes": existing["size_bytes"],
                "storage_prefix": existing["storage_prefix"],
                "tables": existing["tables_schema"].get("tables", []),
                "idempotent": True,
            }

        try:
            parquet_map, tables = await asyncio.to_thread(self._converter, filename, data, self._limits)
        except UploadError as exc:
            raise UploadInvalidError(str(exc)) from exc

        prefix = urn.storage_prefix(next_version)
        total_parquet_bytes = 0
        for table_name, pq_bytes in parquet_map.items():
            total_parquet_bytes += await self._storage.put_bytes(f"{prefix}/{table_name}.parquet", pq_bytes)

        days = retention_days if retention_days is not None else ctx.retention_days
        if days < 1 or days > 3650:
            raise InputError("retention_days deve estar entre 1 e 3650.")
        expires_at = datetime.now(timezone.utc) + timedelta(days=days)
        tables_schema = {"tables": [t.as_dict() for t in tables]}

        saved = await self._catalog.upsert_dataset_version(
            tenant_id=ctx.tenant_id,
            project_id=ctx.project_id,
            slug=clean_slug,
            urn=str(urn),
            description=description.strip(),
            file_sha256=file_sha256,
            storage_prefix=prefix,
            tables_schema=tables_schema,
            size_bytes=total_parquet_bytes,
            expires_at=expires_at,
        )

        # DP-02: indexação vetorial de metadados de esquema (nunca células brutas)
        summary = build_schema_summary(
            slug=clean_slug,
            urn=str(urn),
            description=description,
            tables=tables,
        )
        vector = await self._embeddings.embed_text(summary)
        await self._vectors.upsert_embedding(
            project_id=ctx.project_id,
            dataset_version_id=saved["version_id"],
            model_name=self._embeddings.model_name,
            summary_text=summary,
            embedding=vector,
        )

        return {
            "dataset_id": str(saved["id"]),
            "urn": saved["urn"],
            "slug": saved["slug"],
            "version": saved["current_version"],
            "description": saved["description"],
            "size_bytes": saved["size_bytes"],
            "storage_prefix": saved["storage_prefix"],
            "tables": tables_schema["tables"],
            "idempotent": False,
        }

    async def list_datasets(
        self,
        ctx: AuthContext,
        *,
        page: int = 1,
        size: int = 20,
        q: str | None = None,
    ) -> dict[str, Any]:
        if q and q.strip():
            query_vec = await self._embeddings.embed_text(q.strip())
            matches = await self._vectors.search_similar(
                project_id=ctx.project_id,
                query_embedding=query_vec,
                limit=min(size, 20),
            )
            items = []
            for m in matches:
                ds = await self._catalog.get_dataset(project_id=ctx.project_id, dataset_id=m.dataset_id)
                if ds is None:
                    continue
                items.append(
                    {
                        "dataset_id": str(ds["id"]),
                        "urn": ds["urn"],
                        "slug": ds["slug"],
                        "description": ds["description"],
                        "version": ds["current_version"],
                        "size_bytes": ds["size_bytes"],
                        "tables": ds["tables_schema"].get("tables", []),
                        "score": m.score,
                    }
                )
            return {"items": items, "total": len(items), "page": 1, "size": size, "mode": "semantic"}

        rows, total = await self._catalog.list_datasets(project_id=ctx.project_id, page=page, size=size)
        return {
            "items": [
                {
                    "dataset_id": str(ds["id"]),
                    "urn": ds["urn"],
                    "slug": ds["slug"],
                    "description": ds["description"],
                    "version": ds["current_version"],
                    "size_bytes": ds["size_bytes"],
                    "tables": ds["tables_schema"].get("tables", []),
                }
                for ds in rows
            ],
            "total": total,
            "page": page,
            "size": size,
            "mode": "catalog",
        }

    async def get_schema(self, ctx: AuthContext, *, dataset_id: UUID) -> dict[str, Any]:
        ds = await self._catalog.get_dataset(project_id=ctx.project_id, dataset_id=dataset_id)
        if ds is None:
            raise DatasetNotFoundError("Dataset não encontrado neste projeto.")
        return {
            "dataset_id": str(ds["id"]),
            "urn": ds["urn"],
            "slug": ds["slug"],
            "description": ds["description"],
            "version": ds["current_version"],
            "size_bytes": ds["size_bytes"],
            "storage_prefix": ds["storage_prefix"],
            "tables": ds["tables_schema"].get("tables", []),
        }

    async def resolve_mounts(
        self,
        ctx: AuthContext,
        *,
        question: str,
        dataset_ids: Sequence[UUID] | None = None,
        urns: Sequence[str] | None = None,
        max_datasets: int = 5,
    ) -> list[DatasetMount]:
        """Resolve 1..5 datasets autorizados no projeto (explícitos por ID/URN ou via descoberta pgvector)."""
        cap = max(1, min(max_datasets, 5))
        records: list[dict[str, Any]] = []
        seen_ids: set[UUID] = set()

        if dataset_ids:
            if len(dataset_ids) > 5:
                raise InputError("Selecione no máximo 5 datasets por consulta.")
            for did in dataset_ids:
                ds = await self._catalog.get_dataset(project_id=ctx.project_id, dataset_id=did)
                if ds is None:
                    raise DatasetNotFoundError("Dataset não encontrado neste projeto.")
                if ds["id"] not in seen_ids:
                    seen_ids.add(ds["id"])
                    records.append(ds)

        if urns:
            get_by_urn = getattr(self._catalog, "get_dataset_by_urn", None)
            if len(seen_ids) + len(urns) > 5:
                raise InputError("Selecione no máximo 5 datasets por consulta.")
            for raw_urn in urns:
                if not callable(get_by_urn):
                    raise DatasetNotFoundError("Dataset não encontrado neste projeto.")
                ds = await get_by_urn(project_id=ctx.project_id, urn=raw_urn.strip())
                if ds is None:
                    raise DatasetNotFoundError("Dataset não encontrado neste projeto.")
                if ds["id"] not in seen_ids:
                    seen_ids.add(ds["id"])
                    records.append(ds)

        if not records:
            query_vec = await self._embeddings.embed_text(question)
            matches = await self._vectors.search_similar(
                project_id=ctx.project_id,
                query_embedding=query_vec,
                limit=cap,
            )
            for m in matches:
                ds = await self._catalog.get_dataset(project_id=ctx.project_id, dataset_id=m.dataset_id)
                if ds is not None and ds["id"] not in seen_ids:
                    seen_ids.add(ds["id"])
                    records.append(ds)

        if not records:
            raise DatasetNotFoundError("Nenhum dataset disponível neste projeto para responder à pergunta.")

        return [
            DatasetMount(
                dataset_id=ds["id"],
                urn=DatasetURN.parse(ds["urn"]),
                version=int(ds["current_version"]),
                storage_prefix=str(ds["storage_prefix"]),
                tables=tables_from_schema_json(ds["tables_schema"]),
            )
            for ds in records[:cap]
        ]

    async def delete_dataset(
        self,
        ctx: AuthContext,
        *,
        dataset_id: UUID,
        purge: bool = False,
    ) -> dict[str, Any]:
        soft_deleted = await self._catalog.soft_delete_dataset(
            project_id=ctx.project_id,
            dataset_id=dataset_id,
        )
        if not soft_deleted:
            raise DatasetNotFoundError("Dataset não encontrado neste projeto.")

        # Vetores são apagados imediatamente mesmo no soft-delete (LGPD / DP-03)
        await self._vectors.delete_by_dataset(project_id=ctx.project_id, dataset_id=dataset_id)

        purged_files = 0
        if purge and isinstance(soft_deleted, dict):
            for prefix in soft_deleted.get("all_storage_prefixes", []):
                if prefix:
                    purged_files += await self._storage.delete_prefix(prefix)
            hard_del = getattr(self._catalog, "hard_delete_dataset", None)
            if callable(hard_del):
                await hard_del(project_id=ctx.project_id, dataset_id=dataset_id)

        return {"deleted": True, "purged": bool(purge), "files_removed": purged_files}

    async def purge_expired(self, *, now: datetime | None = None) -> dict[str, int]:
        """Job DP-03 idempotente: expurga fisicamente Parquets e registros vencidos ou soft-deleted."""
        ref = now or datetime.now(timezone.utc)
        list_expired = getattr(self._catalog, "list_expired_or_deleted", None)
        hard_del = getattr(self._catalog, "hard_delete_dataset", None)
        if not callable(list_expired) or not callable(hard_del):
            return {"datasets_purged": 0, "files_removed": 0}

        candidates = await list_expired(now=ref)
        datasets_purged = 0
        files_removed = 0
        for ds in candidates:
            await self._vectors.delete_by_dataset(project_id=ds["project_id"], dataset_id=ds["id"])
            for prefix in ds.get("all_storage_prefixes", []):
                if prefix:
                    files_removed += await self._storage.delete_prefix(prefix)
            if await hard_del(project_id=ds["project_id"], dataset_id=ds["id"]):
                datasets_purged += 1
        return {"datasets_purged": datasets_purged, "files_removed": files_removed}
