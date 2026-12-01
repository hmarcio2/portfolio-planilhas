"""Portas Hexagonais (Protocol) da Plataforma v2.0 (ADR-000, ADR-015, ADR-017, ADR-018).

Camada de domínio puro: define apenas contratos (`typing.Protocol`) e DTOs simples,
sem importar adaptadores concretos (SQLAlchemy, asyncpg, DuckDB, MinIO/S3, FastAPI).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol, Sequence, runtime_checkable
from uuid import UUID

from .models import TableInfo
from .sql_guard import QueryResult
from .urn import A2ATaskState, DatasetURN


@dataclass(frozen=True)
class DatasetMount:
    """Descritor de um dataset autorizado a ser montado no motor analítico (QueryEnginePort)."""

    dataset_id: UUID
    urn: DatasetURN
    version: int
    storage_prefix: str
    tables: tuple[TableInfo, ...]


@dataclass(frozen=True)
class SemanticMatch:
    """Resultado de busca semântica no catálogo vetorial (DP-02 · pgvector)."""

    dataset_id: UUID
    dataset_version_id: UUID
    urn: str
    slug: str
    score: float
    summary_text: str


@runtime_checkable
class StoragePort(Protocol):
    """Porta de armazenamento de Parquets particionados por tenant/project/dataset/vN."""

    async def put_bytes(self, key: str, data: bytes) -> int: ...

    async def get_bytes(self, key: str) -> bytes: ...

    async def exists(self, key: str) -> bool: ...

    async def list_prefix(self, prefix: str) -> list[str]: ...

    async def delete_prefix(self, prefix: str) -> int: ...

    async def health_check(self) -> bool: ...


@runtime_checkable
class QueryEnginePort(Protocol):
    """Porta analítica (implementada por DuckDB embutido hoje e duckdb-runner futuro · ADR-015)."""

    def validate_sql(self, sql: str) -> str: ...

    async def describe_tables(self, mounts: Sequence[DatasetMount]) -> list[TableInfo]: ...

    async def execute_sql(
        self,
        mounts: Sequence[DatasetMount],
        sql: str,
        *,
        timeout_s: float = 10.0,
    ) -> QueryResult: ...


@runtime_checkable
class EmbeddingPort(Protocol):
    """Porta de geração de vetores para indexação de esquemas (DP-02)."""

    @property
    def model_name(self) -> str: ...

    @property
    def dimensions(self) -> int: ...

    async def embed_text(self, text: str) -> list[float]: ...


@runtime_checkable
class VectorCatalogPort(Protocol):
    """Porta de persistência e busca vetorial em `dataset_embeddings` (sempre filtrada por project_id)."""

    async def upsert_embedding(
        self,
        *,
        project_id: UUID,
        dataset_version_id: UUID,
        model_name: str,
        summary_text: str,
        embedding: Sequence[float],
    ) -> None: ...

    async def search_similar(
        self,
        *,
        project_id: UUID,
        query_embedding: Sequence[float],
        limit: int = 5,
    ) -> list[SemanticMatch]: ...

    async def delete_by_dataset(self, *, project_id: UUID, dataset_id: UUID) -> int: ...


@runtime_checkable
class TenancyRepositoryPort(Protocol):
    """Porta de persistência do Bounded Context `tenancy` (tenants, projects, api_keys, usage)."""

    async def create_tenant(self, *, slug: str, name: str) -> dict[str, Any]: ...

    async def create_project(
        self,
        *,
        tenant_id: UUID,
        slug: str,
        name: str,
        daily_query_limit: int = 500,
        retention_days: int = 30,
    ) -> dict[str, Any]: ...

    async def create_api_key(
        self,
        *,
        project_id: UUID,
        name: str,
        key_prefix: str,
        key_hash: str,
        scopes: Sequence[str],
    ) -> dict[str, Any]: ...

    async def revoke_api_key(self, *, key_id: UUID) -> bool: ...

    async def lookup_active_key(self, *, key_hash: str) -> dict[str, Any] | None: ...

    async def record_usage(
        self,
        *,
        project_id: UUID,
        channel: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cost_usd: Decimal = Decimal("0"),
    ) -> None: ...

    async def count_daily_queries(self, *, project_id: UUID, since: datetime) -> int: ...


@runtime_checkable
class CatalogRepositoryPort(Protocol):
    """Porta de persistência do Bounded Context `catalog` (datasets e versões)."""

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
    ) -> dict[str, Any]: ...

    async def list_datasets(
        self,
        *,
        project_id: UUID,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]: ...

    async def get_dataset(self, *, project_id: UUID, dataset_id: UUID) -> dict[str, Any] | None: ...

    async def soft_delete_dataset(self, *, project_id: UUID, dataset_id: UUID) -> bool: ...


@runtime_checkable
class TaskRepositoryPort(Protocol):
    """Porta de persistência do ciclo de vida de Tasks A2A (`a2a_tasks`)."""

    async def create_task(
        self,
        *,
        project_id: UUID,
        context_id: str | None,
        request_payload: dict[str, Any],
        state: A2ATaskState = A2ATaskState.SUBMITTED,
    ) -> dict[str, Any]: ...

    async def get_task(self, *, project_id: UUID, task_id: UUID) -> dict[str, Any] | None: ...

    async def update_task(
        self,
        *,
        project_id: UUID,
        task_id: UUID,
        state: A2ATaskState,
        artifacts: list[dict[str, Any]] | None = None,
        error_id: str | None = None,
    ) -> dict[str, Any] | None: ...


@runtime_checkable
class ConversationRepositoryPort(Protocol):
    """Porta de persistência de conversas REST e entradas de relatório (`conversations`)."""

    async def get_conversation(self, *, project_id: UUID, conversation_id: UUID) -> dict[str, Any] | None: ...

    async def append_turn(
        self,
        *,
        project_id: UUID,
        conversation_id: UUID | None,
        messages: list[dict[str, Any]],
        report_entry: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...
