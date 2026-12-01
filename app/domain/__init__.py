"""Camada de domínio puro: modelos, URNs, portas hexagonais, guarda SQL, ancoragem e relatório.

Regra arquitetural (ADR-000): este pacote NÃO importa FastAPI, Starlette, SQLAlchemy,
asyncpg, services/, infrastructure/ nem agents/.
"""

from .grounding import MIN_CHECKED, REL_TOL, numbers_in_tool_result, parse_numbers, unverified_numbers
from .models import ColumnInfo, Dataset, Limits, StoreFull, TableInfo, UploadError, quote_ident
from .ports import (
    CatalogRepositoryPort,
    ConversationRepositoryPort,
    DatasetMount,
    EmbeddingPort,
    QueryEnginePort,
    SemanticMatch,
    StoragePort,
    TaskRepositoryPort,
    TenancyRepositoryPort,
    VectorCatalogPort,
)
from .report import build_conversation_report, build_report
from .sql_guard import MAX_CELL_CHARS, QueryResult, SQLRejected, jsonable, run_query, validate
from .urn import (
    ALL_SCOPES,
    A2ATaskState,
    AuthContext,
    AuthScope,
    DatasetURN,
    TERMINAL_TASK_STATES,
    validate_slug,
)

__all__ = [
    "ALL_SCOPES",
    "A2ATaskState",
    "AuthContext",
    "AuthScope",
    "CatalogRepositoryPort",
    "ColumnInfo",
    "ConversationRepositoryPort",
    "Dataset",
    "DatasetMount",
    "DatasetURN",
    "EmbeddingPort",
    "Limits",
    "MAX_CELL_CHARS",
    "MIN_CHECKED",
    "QueryEnginePort",
    "QueryResult",
    "REL_TOL",
    "SQLRejected",
    "SemanticMatch",
    "StoragePort",
    "StoreFull",
    "TERMINAL_TASK_STATES",
    "TableInfo",
    "TaskRepositoryPort",
    "TenancyRepositoryPort",
    "UploadError",
    "VectorCatalogPort",
    "build_conversation_report",
    "build_report",
    "jsonable",
    "numbers_in_tool_result",
    "parse_numbers",
    "quote_ident",
    "run_query",
    "unverified_numbers",
    "validate",
    "validate_slug",
]
