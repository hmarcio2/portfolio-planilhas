"""Raiz de composição da API do Agente Analista de Planilhas (Plataforma v2.0 + Demo)."""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from portfolio_core import LLMProvider, Settings, Tracer

from app.api import (
    build_a2a_router,
    build_admin_router,
    build_container,
    build_datasets_router,
    build_demo_router,
    build_query_router,
    build_router,
)
from app.core import APP_NAME, AppConfig, RequestIDMiddleware, config_fingerprint, install_error_handlers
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
from app.services import DatasetStore

logger = logging.getLogger("portfolio.sheets")

BASE_DIR = Path(__file__).resolve().parent.parent


def create_app(
    settings: Settings | None = None,
    provider: LLMProvider | None = None,
    store: DatasetStore | None = None,
    tracer: Tracer | None = None,
    config: AppConfig | None = None,
    db: DatabaseManager | None = None,
    storage: StoragePort | None = None,
    embeddings: EmbeddingPort | None = None,
    tenancy_repo: TenancyRepositoryPort | None = None,
    catalog_repo: CatalogRepositoryPort | None = None,
    vector_repo: VectorCatalogPort | None = None,
    conversation_repo: ConversationRepositoryPort | None = None,
    task_repo: TaskRepositoryPort | None = None,
) -> FastAPI:
    container = build_container(
        settings=settings,
        config=config,
        provider=provider,
        store=store,
        tracer=tracer,
        db=db,
        storage=storage,
        embeddings=embeddings,
        tenancy_repo=tenancy_repo,
        catalog_repo=catalog_repo,
        vector_repo=vector_repo,
        conversation_repo=conversation_repo,
        task_repo=task_repo,
    )

    async def janitor():
        while True:
            await asyncio.sleep(60)
            container.store.cleanup()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if container.config.fingerprint_enabled:
            logger.info(
                json.dumps(
                    {"event": "config.fingerprint", "fingerprint": config_fingerprint(container.config)},
                    ensure_ascii=False,
                )
            )
        task = asyncio.create_task(janitor())
        yield
        task.cancel()
        container.store.close_all()
        if container.db is not None:
            await container.db.dispose()
        await asyncio.to_thread(container.tracer.shutdown)

    app = FastAPI(title="Agente analista de planilhas", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.container = container
    app.add_middleware(RequestIDMiddleware)
    install_error_handlers(app)
    app.include_router(build_router(container))
    app.include_router(build_demo_router(container))
    app.include_router(build_admin_router(container))
    app.include_router(build_datasets_router(container))
    app.include_router(build_query_router(container))
    app.include_router(build_a2a_router(container))
    app.mount("/", StaticFiles(directory=BASE_DIR / "web", html=True), name="web")
    return app
