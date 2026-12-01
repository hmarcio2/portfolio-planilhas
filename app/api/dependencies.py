"""Raiz de composição (DI) e singletons gerenciados no lifespan (PD-14)."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

from portfolio_core import DailyBudget, LLMProvider, RateLimiter, SessionStore, Settings, Tracer

from app.agents.sheets_analyst import SheetsAnalystAgent, create_agent
from app.application.a2a_uc import A2AUseCase
from app.application.ingestion_uc import IngestionUseCase
from app.application.query_uc import QueryUseCase
from app.application.tenancy_uc import TenancyUseCase
from app.core.config import AppConfig
from app.domain import (
    CatalogRepositoryPort,
    ConversationRepositoryPort,
    EmbeddingPort,
    StoragePort,
    TaskRepositoryPort,
    TenancyRepositoryPort,
    VectorCatalogPort,
)
from app.infrastructure.db import DatabaseManager
from app.infrastructure.db.catalog_repo import SqlAlchemyCatalogRepository
from app.infrastructure.db.conversation_repo import SqlAlchemyConversationRepository
from app.infrastructure.db.task_repo import SqlAlchemyTaskRepository
from app.infrastructure.db.tenancy_repo import SqlAlchemyTenancyRepository
from app.infrastructure.db.vector_repo import SqlAlchemyVectorCatalogRepository
from app.services import DatasetStore, IssuedTraces, create_llm_provider, create_tracer
from app.services.duckdb_engine import DuckDBSandboxEngine
from app.services.embeddings import create_embedding_adapter
from app.services.parquet_storage import LocalFileStorage, convert_spreadsheet_to_parquets


@dataclass
class AppContainer:
    """Agrupa todas as dependências da aplicação para fácil substituição em testes."""

    config: AppConfig
    provider: LLMProvider
    tracer: Tracer
    store: DatasetStore
    sessions: SessionStore
    issued_traces: IssuedTraces
    chat_limiter: RateLimiter
    upload_limiter: RateLimiter
    feedback_limiter: RateLimiter
    budget: DailyBudget
    agent: SheetsAnalystAgent
    storage: StoragePort
    embeddings: EmbeddingPort
    query_engine: DuckDBSandboxEngine
    db: DatabaseManager | None = None
    tenancy_uc: TenancyUseCase | None = None
    ingestion_uc: IngestionUseCase | None = None
    query_uc: QueryUseCase | None = None
    a2a_uc: A2AUseCase | None = None


def build_container(
    *,
    settings: Settings | None = None,
    config: AppConfig | None = None,
    provider: LLMProvider | None = None,
    store: DatasetStore | None = None,
    tracer: Tracer | None = None,
    db: DatabaseManager | None = None,
    storage: StoragePort | None = None,
    embeddings: EmbeddingPort | None = None,
    tenancy_repo: TenancyRepositoryPort | None = None,
    catalog_repo: CatalogRepositoryPort | None = None,
    vector_repo: VectorCatalogPort | None = None,
    conversation_repo: ConversationRepositoryPort | None = None,
    task_repo: TaskRepositoryPort | None = None,
) -> AppContainer:
    resolved_config = config or AppConfig.from_env(settings=settings)
    llm_settings = resolved_config.llm
    resolved_provider = provider or create_llm_provider(llm_settings)
    resolved_tracer = tracer or create_tracer()
    resolved_store = store or DatasetStore(resolved_config.limits)
    resolved_storage: StoragePort = storage or LocalFileStorage(resolved_config.storage_root)
    resolved_embeddings: EmbeddingPort = embeddings or create_embedding_adapter(
        model_name=resolved_config.embedding_model,
        dimensions=resolved_config.embedding_dimensions,
    )
    resolved_engine = DuckDBSandboxEngine(
        resolved_storage,
        max_concurrent=resolved_config.max_concurrent_duckdb,
    )

    resolved_db = db
    if resolved_db is None and resolved_config.database_url:
        resolved_db = DatabaseManager(resolved_config.database_url)

    resolved_tenancy_repo = tenancy_repo
    if resolved_tenancy_repo is None and resolved_db is not None:
        resolved_tenancy_repo = SqlAlchemyTenancyRepository(resolved_db)
    tenancy_uc = TenancyUseCase(resolved_tenancy_repo) if resolved_tenancy_repo is not None else None

    resolved_catalog_repo = catalog_repo
    if resolved_catalog_repo is None and resolved_db is not None:
        resolved_catalog_repo = SqlAlchemyCatalogRepository(resolved_db)

    resolved_vector_repo = vector_repo
    if resolved_vector_repo is None and resolved_db is not None:
        resolved_vector_repo = SqlAlchemyVectorCatalogRepository(resolved_db)

    resolved_conv_repo = conversation_repo
    if resolved_conv_repo is None and resolved_db is not None:
        resolved_conv_repo = SqlAlchemyConversationRepository(resolved_db)

    resolved_task_repo = task_repo
    if resolved_task_repo is None and resolved_db is not None:
        resolved_task_repo = SqlAlchemyTaskRepository(resolved_db)

    ingestion_uc: IngestionUseCase | None = None
    if resolved_catalog_repo is not None and resolved_vector_repo is not None:
        auth_limits = dataclasses.replace(
            resolved_config.limits,
            max_bytes=int(resolved_config.auth_max_mb * 1024 * 1024),
        )
        ingestion_uc = IngestionUseCase(
            catalog=resolved_catalog_repo,
            vectors=resolved_vector_repo,
            storage=resolved_storage,
            embeddings=resolved_embeddings,
            converter=convert_spreadsheet_to_parquets,
            auth_limits=auth_limits,
        )

    issued_traces = IssuedTraces(ttl=max(resolved_config.limits.ttl_seconds, llm_settings.session_ttl_seconds))
    agent = create_agent(
        resolved_provider,
        model=llm_settings.model or None,
        model_parameters={"temperature": llm_settings.temperature, "max_tokens": llm_settings.max_tokens},
    )

    query_uc: QueryUseCase | None = None
    if tenancy_uc is not None and ingestion_uc is not None and resolved_conv_repo is not None:
        query_uc = QueryUseCase(
            tenancy_uc=tenancy_uc,
            ingestion_uc=ingestion_uc,
            engine=resolved_engine,
            conversations=resolved_conv_repo,
            agent=agent,
            tracer=resolved_tracer,
            model_name=llm_settings.model or llm_settings.provider,
            issued_traces=issued_traces,
            max_message_chars=llm_settings.max_message_chars,
        )

    a2a_uc: A2AUseCase | None = None
    if query_uc is not None and resolved_task_repo is not None:
        a2a_uc = A2AUseCase(tasks=resolved_task_repo, query_uc=query_uc)

    return AppContainer(
        config=resolved_config,
        provider=resolved_provider,
        tracer=resolved_tracer,
        store=resolved_store,
        sessions=SessionStore(ttl=llm_settings.session_ttl_seconds, max_messages=llm_settings.max_history_messages),
        issued_traces=issued_traces,
        chat_limiter=RateLimiter(llm_settings.rate_limit_per_minute),
        upload_limiter=RateLimiter(resolved_config.upload_rate_limit_per_minute),
        feedback_limiter=RateLimiter(resolved_config.feedback_rate_limit_per_minute),
        budget=DailyBudget(llm_settings.daily_message_cap),
        agent=agent,
        storage=resolved_storage,
        embeddings=resolved_embeddings,
        query_engine=resolved_engine,
        db=resolved_db,
        tenancy_uc=tenancy_uc,
        ingestion_uc=ingestion_uc,
        query_uc=query_uc,
        a2a_uc=a2a_uc,
    )
