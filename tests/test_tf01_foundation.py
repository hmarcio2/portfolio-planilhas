"""Testes da fundação v2.0 (TF-01 · T-13, URN, Portas Hexagonais, Erros REST/A2A, ORM e /health)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import httpx
import pytest

from app.core.config import AppConfig, config_fingerprint
from app.core.errors import (
    DatasetNotFoundError,
    ForbiddenScopeError,
    ProjectQuotaExceededError,
    TaskNotCancelableError,
    TaskNotFoundError,
    UnauthorizedError,
    to_jsonrpc_error,
)
from app.domain import (
    A2ATaskState,
    ALL_SCOPES,
    AuthContext,
    AuthScope,
    DatasetURN,
    TERMINAL_TASK_STATES,
)
from app.infrastructure.db import (
    Base,
    DatabaseManager,
    new_uuid7,
    normalize_async_database_url,
)
from app.main import create_app
from portfolio_core import Settings


def test_dataset_urn_parse_format_and_storage_prefix():
    urn = DatasetURN("Acme", "Comercial_BR", "vendas-2026")
    assert str(urn) == "urn:sheets:acme:comercial_br:vendas-2026"
    assert urn.storage_prefix(1) == "tenants/acme/projects/comercial_br/datasets/vendas-2026/v1"
    assert DatasetURN.parse("urn:sheets:acme:comercial_br:vendas-2026") == urn

    for bad in (
        "urn:other:acme:proj:ds",
        "urn:sheets:acme:proj",
        "urn:sheets:../etc:proj:ds",
        "urn:sheets:acme:proj:ds/evil",
        "urn:sheets:-bad:proj:ds",
    ):
        with pytest.raises(ValueError):
            DatasetURN.parse(bad)

    with pytest.raises(ValueError):
        urn.storage_prefix(0)


def test_auth_context_and_task_states():
    ctx = AuthContext(
        tenant_id=new_uuid7(),
        tenant_slug="acme",
        project_id=new_uuid7(),
        project_slug="comercial",
        key_id=new_uuid7(),
        scopes=frozenset({AuthScope.DATASETS_READ.value, AuthScope.AGENT_QUERY.value}),
        daily_query_limit=500,
        retention_days=30,
    )
    assert ctx.has_scope(AuthScope.DATASETS_READ)
    assert ctx.has_scope("agent:query")
    assert not ctx.has_scope(AuthScope.DATASETS_WRITE)
    assert ALL_SCOPES == {"datasets:read", "datasets:write", "agent:query"}
    assert A2ATaskState.COMPLETED in TERMINAL_TASK_STATES
    assert A2ATaskState.WORKING not in TERMINAL_TASK_STATES


def test_config_fingerprint_masks_v2_database_and_admin_secrets():
    """T-13: DATABASE_URL, ADMIN_API_KEY, S3_SECRET_KEY e SENTRY_DSN jamais vazam no fingerprint."""
    db_secret = "postgresql+asyncpg://user_planilhas:SUPER_SENHA_999@data-postgres:5432/db_planilhas"
    admin_secret = "adm_super_secreto_123456"
    s3_secret = "minio_secret_xyz"
    sentry_secret = "https://abc123@o123.ingest.sentry.io/456"
    env = {
        "DATABASE_URL": db_secret,
        "ADMIN_API_KEY": admin_secret,
        "S3_SECRET_KEY": s3_secret,
        "SENTRY_DSN": sentry_secret,
        "STORAGE_BACKEND": "fs",
        "PORTFOLIO_SHEETS_AUTH_MAX_MB": "25",
        "PORTFOLIO_SHEETS_MAX_CONCURRENT_DUCKDB": "3",
    }
    cfg = AppConfig.from_env(settings=Settings(provider="echo"), env=env)
    fp = config_fingerprint(cfg, env=env)
    dumped = json.dumps(fp, ensure_ascii=False)

    for raw_secret in (db_secret, admin_secret, s3_secret, sentry_secret, "SUPER_SENHA_999"):
        assert raw_secret not in dumped

    assert fp["database"]["configured"] is True
    assert fp["storage"]["backend"] == "fs"
    assert fp["limits"]["auth_max_mb"] == 25.0
    assert fp["limits"]["max_concurrent_duckdb"] == 3
    assert fp["secrets"]["DATABASE_URL"].startswith("definida (len=")
    assert fp["secrets"]["ADMIN_API_KEY"].startswith("definida (len=")
    assert fp["observability"]["sentry_enabled"] is True


def test_v2_errors_and_a2a_jsonrpc_mapping():
    cases = [
        (UnauthorizedError("Sem chave"), 401, "UNAUTHORIZED", -32001),
        (ForbiddenScopeError("Sem escopo"), 403, "FORBIDDEN_SCOPE", -32003),
        (DatasetNotFoundError("Dataset ausente"), 404, "DATASET_NOT_FOUND", -32004),
        (TaskNotFoundError("Task ausente"), 404, "TASK_NOT_FOUND", -32001),
        (TaskNotCancelableError("Já finalizada"), 409, "TASK_NOT_CANCELABLE", -32002),
        (ProjectQuotaExceededError("Cota atingida"), 429, "PROJECT_QUOTA_EXCEEDED", -32029),
    ]
    for exc, http_status, code, rpc_code in cases:
        assert exc.status_code == http_status
        assert exc.code == code
        assert exc.jsonrpc_code == rpc_code
        envelope = to_jsonrpc_error(exc, rpc_id="req-1", request_id="req_abc", error_id="err_123")
        assert envelope["jsonrpc"] == "2.0"
        assert envelope["id"] == "req-1"
        assert envelope["error"]["code"] == rpc_code
        assert envelope["error"]["data"]["code"] == code
        assert envelope["error"]["data"]["error_id"] == "err_123"
        assert envelope["error"]["data"]["request_id"] == "req_abc"


def test_orm_metadata_defines_all_9_tables_and_required_indexes():
    tables = Base.metadata.tables
    expected_tables = {
        "tenants",
        "projects",
        "api_keys",
        "datasets",
        "dataset_versions",
        "dataset_embeddings",
        "a2a_tasks",
        "conversations",
        "usage_events",
    }
    assert set(tables.keys()) == expected_tables

    index_names = {idx.name for tbl in tables.values() for idx in tbl.indexes}
    for required_index in (
        "uq_tenants_slug_active",
        "uq_projects_tenant_slug_active",
        "uq_datasets_urn_active",
        "uq_datasets_project_slug_active",
        "ix_datasets_project_deleted",
        "ix_dataset_versions_tables_schema_gin",
        "ix_dataset_embeddings_hnsw",
        "ix_dataset_embeddings_project_id",
        "ix_a2a_tasks_project_state_updated",
        "ix_conversations_project_updated",
        "ix_usage_events_project_occurred",
    ):
        assert required_index in index_names, f"Índice ausente no ORM: {required_index}"

    u1, u2 = new_uuid7(), new_uuid7()
    assert isinstance(u1, uuid.UUID) and isinstance(u2, uuid.UUID)
    assert u1.version == 7
    assert normalize_async_database_url("postgresql://u:p@h:5432/db").startswith("postgresql+asyncpg://")


@pytest.mark.asyncio
async def test_health_reports_db_and_storage_statuses(tmp_path: Path):
    cfg = AppConfig.from_env(
        settings=Settings(provider="echo"),
        env={"STORAGE_ROOT": str(tmp_path / "parquet")},
    )
    app = create_app(config=cfg)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["db"] == "disabled"
        assert body["storage"] == "ok"
        assert body["agent"] == "AGT-01"


@pytest.mark.asyncio
async def test_health_returns_503_when_db_ping_fails(tmp_path: Path):
    class _BrokenDB:
        async def ping(self) -> bool:
            return False

        async def dispose(self) -> None:
            return None

    cfg = AppConfig.from_env(
        settings=Settings(provider="echo"),
        env={"STORAGE_ROOT": str(tmp_path / "parquet")},
    )
    app = create_app(config=cfg, db=_BrokenDB())  # type: ignore[arg-type]
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/health")
        assert res.status_code == 503
        body = res.json()
        assert body["status"] == "degraded"
        assert body["db"] == "error"
