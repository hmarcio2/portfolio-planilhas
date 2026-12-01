"""Camada de persistência assíncrona (SQLAlchemy 2.0 + asyncpg + pgvector) para db_planilhas."""

from .base import Base, EMBEDDING_DIMENSIONS, new_uuid7
from .models import (
    A2ATaskModel,
    ApiKeyModel,
    ConversationModel,
    DatasetEmbeddingModel,
    DatasetModel,
    DatasetVersionModel,
    ProjectModel,
    TenantModel,
    UsageEventModel,
)
from .session import DatabaseManager, normalize_async_database_url

__all__ = [
    "A2ATaskModel",
    "ApiKeyModel",
    "Base",
    "ConversationModel",
    "DatabaseManager",
    "DatasetEmbeddingModel",
    "DatasetModel",
    "DatasetVersionModel",
    "EMBEDDING_DIMENSIONS",
    "ProjectModel",
    "TenantModel",
    "UsageEventModel",
    "new_uuid7",
    "normalize_async_database_url",
]
