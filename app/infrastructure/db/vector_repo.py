"""Repositórios de Catálogo Semântico Vetorial (`dataset_embeddings` · pgvector HNSW e In-Memory)."""

from __future__ import annotations

import math
from typing import Any, Sequence
from uuid import UUID

from sqlalchemy import delete, select

from app.domain import SemanticMatch

from .catalog_repo import InMemoryCatalogRepository
from .models import DatasetEmbeddingModel, DatasetModel, DatasetVersionModel
from .session import DatabaseManager


def _cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class SqlAlchemyVectorCatalogRepository:
    """Adaptador PostgreSQL + pgvector do `VectorCatalogPort` (filtro obrigatório por `project_id`)."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def upsert_embedding(
        self,
        *,
        project_id: UUID,
        dataset_version_id: UUID,
        model_name: str,
        summary_text: str,
        embedding: Sequence[float],
    ) -> None:
        async with self._db.session() as sess:
            stmt = select(DatasetEmbeddingModel).where(
                DatasetEmbeddingModel.dataset_version_id == dataset_version_id,
                DatasetEmbeddingModel.model_name == model_name,
            )
            existing = (await sess.execute(stmt)).scalar_one_or_none()
            vec = [float(x) for x in embedding]
            if existing is None:
                sess.add(
                    DatasetEmbeddingModel(
                        project_id=project_id,
                        dataset_version_id=dataset_version_id,
                        model_name=model_name,
                        summary_text=summary_text,
                        embedding=vec,
                    )
                )
            else:
                existing.summary_text = summary_text
                existing.embedding = vec
            await sess.commit()

    async def search_similar(
        self,
        *,
        project_id: UUID,
        query_embedding: Sequence[float],
        limit: int = 5,
    ) -> list[SemanticMatch]:
        async with self._db.session() as sess:
            vec = [float(x) for x in query_embedding]
            distance_expr = DatasetEmbeddingModel.embedding.cosine_distance(vec)
            stmt = (
                select(
                    DatasetModel.id,
                    DatasetEmbeddingModel.dataset_version_id,
                    DatasetModel.urn,
                    DatasetModel.slug,
                    DatasetEmbeddingModel.summary_text,
                    distance_expr.label("distance"),
                )
                .join(DatasetVersionModel, DatasetEmbeddingModel.dataset_version_id == DatasetVersionModel.id)
                .join(DatasetModel, DatasetVersionModel.dataset_id == DatasetModel.id)
                .where(
                    DatasetEmbeddingModel.project_id == project_id,
                    DatasetModel.project_id == project_id,
                    DatasetModel.deleted_at.is_(None),
                    DatasetVersionModel.version == DatasetModel.current_version,
                )
                .order_by(distance_expr.asc())
                .limit(limit)
            )
            rows = (await sess.execute(stmt)).all()
            return [
                SemanticMatch(
                    dataset_id=r.id,
                    dataset_version_id=r.dataset_version_id,
                    urn=r.urn,
                    slug=r.slug,
                    score=round(max(0.0, 1.0 - float(r.distance)), 6),
                    summary_text=r.summary_text,
                )
                for r in rows
            ]

    async def delete_by_dataset(self, *, project_id: UUID, dataset_id: UUID) -> int:
        async with self._db.session() as sess:
            ver_ids_stmt = select(DatasetVersionModel.id).where(DatasetVersionModel.dataset_id == dataset_id)
            stmt = delete(DatasetEmbeddingModel).where(
                DatasetEmbeddingModel.project_id == project_id,
                DatasetEmbeddingModel.dataset_version_id.in_(ver_ids_stmt),
            )
            res = await sess.execute(stmt)
            await sess.commit()
            return int(res.rowcount or 0)


class InMemoryVectorCatalogRepository:
    """Adaptador em memória do `VectorCatalogPort` com similaridade cosseno exata."""

    def __init__(self, catalog: InMemoryCatalogRepository) -> None:
        self._catalog = catalog
        self.rows: dict[tuple[UUID, str], dict[str, Any]] = {}

    async def upsert_embedding(
        self,
        *,
        project_id: UUID,
        dataset_version_id: UUID,
        model_name: str,
        summary_text: str,
        embedding: Sequence[float],
    ) -> None:
        self.rows[(dataset_version_id, model_name)] = {
            "project_id": project_id,
            "dataset_version_id": dataset_version_id,
            "model_name": model_name,
            "summary_text": summary_text,
            "embedding": [float(x) for x in embedding],
        }

    async def search_similar(
        self,
        *,
        project_id: UUID,
        query_embedding: Sequence[float],
        limit: int = 5,
    ) -> list[SemanticMatch]:
        matches: list[SemanticMatch] = []
        for row in self.rows.values():
            if row["project_id"] != project_id:
                continue
            ds = self._find_active_current_dataset(project_id, row["dataset_version_id"])
            if ds is None:
                continue
            sim = _cosine_similarity(query_embedding, row["embedding"])
            matches.append(
                SemanticMatch(
                    dataset_id=ds["id"],
                    dataset_version_id=row["dataset_version_id"],
                    urn=ds["urn"],
                    slug=ds["slug"],
                    score=round(max(0.0, sim), 6),
                    summary_text=row["summary_text"],
                )
            )
        matches.sort(key=lambda m: m.score, reverse=True)
        return matches[:limit]

    async def delete_by_dataset(self, *, project_id: UUID, dataset_id: UUID) -> int:
        ver_ids = {v["id"] for v in self._catalog.versions.get(dataset_id, [])}
        to_remove = [
            key
            for key, row in self.rows.items()
            if row["project_id"] == project_id and row["dataset_version_id"] in ver_ids
        ]
        for key in to_remove:
            self.rows.pop(key, None)
        return len(to_remove)

    def _find_active_current_dataset(self, project_id: UUID, version_id: UUID) -> dict[str, Any] | None:
        for ds in self._catalog.datasets.values():
            if ds["project_id"] != project_id or ds["deleted_at"] is not None:
                continue
            vers = self._catalog.versions.get(ds["id"], [])
            current = next((v for v in vers if v["version"] == ds["current_version"]), None)
            if current is not None and current["id"] == version_id:
                return ds
        return None
