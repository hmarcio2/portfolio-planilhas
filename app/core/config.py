"""Configuração centralizada e fingerprint mascarado no startup (PD-15, PD-16, S-03)."""

from __future__ import annotations

import dataclasses
import os
from dataclasses import dataclass
from typing import Mapping

from portfolio_core import Settings

from app.domain.models import Limits

APP_NAME = "02-agente-planilhas"
APP_VERSION = "2.0.0-alpha.1"

_SECRET_ENV_VARS = (
    "GOOGLE_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
    "DATABASE_URL",
    "ADMIN_API_KEY",
    "MINIO_ROOT_PASSWORD",
    "S3_SECRET_KEY",
    "SENTRY_DSN",
)


def mask_secret(value: str | None) -> str:
    """Nunca expõe o valor real de um segredo: retorna apenas estado e tamanho."""
    if not value:
        return "ausente"
    return f"definida (len={len(value)})"


@dataclass(frozen=True)
class AppConfig:
    """Configuração única e tipada da aplicação (v2.0 Multi-Tenant + REST + A2A + Demo)."""

    llm: Settings
    limits: Limits
    upload_rate_limit_per_minute: int = 5
    feedback_rate_limit_per_minute: int = 20
    fingerprint_enabled: bool = True
    log_json: bool = True
    app_name: str = APP_NAME
    app_version: str = APP_VERSION
    # v2.0 Control Plane, Storage & Multi-Tenant
    database_url: str | None = None
    admin_api_key: str | None = None
    storage_backend: str = "fs"
    storage_root: str = "./data/parquet"
    auth_max_mb: float = 25.0
    max_concurrent_duckdb: int = 2
    embedding_model: str = "text-embedding-004"
    embedding_dimensions: int = 768

    @classmethod
    def from_env(
        cls,
        settings: Settings | None = None,
        env: Mapping[str, str] | None = None,
    ) -> AppConfig:
        source = os.environ if env is None else env
        base = (settings or Settings.from_env()).resolved()
        llm = dataclasses.replace(
            base,
            effort=source.get("PORTFOLIO_SHEETS_EFFORT", "medium"),
            max_tokens=int(source.get("PORTFOLIO_SHEETS_MAX_TOKENS", 4000)),
        )
        limits = Limits(
            max_bytes=int(float(source.get("PORTFOLIO_SHEETS_MAX_MB", 5)) * 1024 * 1024),
            max_rows=int(source.get("PORTFOLIO_SHEETS_MAX_ROWS", 200_000)),
            max_columns=int(source.get("PORTFOLIO_SHEETS_MAX_COLUMNS", 100)),
            max_sheets=int(source.get("PORTFOLIO_SHEETS_MAX_SHEETS", 5)),
            ttl_seconds=float(source.get("PORTFOLIO_SHEETS_TTL_SECONDS", 1800)),
            max_sessions=int(source.get("PORTFOLIO_SHEETS_MAX_SESSIONS", 30)),
        )
        fp_raw = source.get("PORTFOLIO_FINGERPRINT_ENABLED", "true").strip().lower()
        log_raw = source.get("PORTFOLIO_LOG_JSON", "true").strip().lower()
        db_url = (source.get("DATABASE_URL") or "").strip() or None
        admin_key = (source.get("ADMIN_API_KEY") or "").strip() or None
        storage_backend = (source.get("STORAGE_BACKEND") or "fs").strip().lower()
        if storage_backend not in {"fs", "s3"}:
            raise ValueError(f"STORAGE_BACKEND inválido: '{storage_backend}'. Use 'fs' ou 's3'.")
        return cls(
            llm=llm,
            limits=limits,
            upload_rate_limit_per_minute=int(source.get("PORTFOLIO_SHEETS_UPLOAD_RPM", 5)),
            feedback_rate_limit_per_minute=int(source.get("PORTFOLIO_SHEETS_FEEDBACK_RPM", 20)),
            fingerprint_enabled=fp_raw not in {"0", "false", "no", "off"},
            log_json=log_raw not in {"0", "false", "no", "off"},
            database_url=db_url,
            admin_api_key=admin_key,
            storage_backend=storage_backend,
            storage_root=(source.get("STORAGE_ROOT") or "./data/parquet").strip(),
            auth_max_mb=float(source.get("PORTFOLIO_SHEETS_AUTH_MAX_MB", 25)),
            max_concurrent_duckdb=max(1, int(source.get("PORTFOLIO_SHEETS_MAX_CONCURRENT_DUCKDB", 2))),
            embedding_model=(source.get("PORTFOLIO_SHEETS_EMBEDDING_MODEL") or "text-embedding-004").strip(),
            embedding_dimensions=int(source.get("PORTFOLIO_SHEETS_EMBEDDING_DIMENSIONS", 768)),
        )


def config_fingerprint(
    config: AppConfig,
    env: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Resumo auditável da configuração ativa com todos os segredos mascarados."""
    source = os.environ if env is None else env
    secrets_status = {name: mask_secret(source.get(name)) for name in _SECRET_ENV_VARS}
    # Caso database_url/admin_api_key tenham sido passados diretamente no AppConfig, reflete no estado sem vazar valor.
    if config.database_url and secrets_status["DATABASE_URL"] == "ausente":
        secrets_status["DATABASE_URL"] = mask_secret(config.database_url)
    if config.admin_api_key and secrets_status["ADMIN_API_KEY"] == "ausente":
        secrets_status["ADMIN_API_KEY"] = mask_secret(config.admin_api_key)
    langfuse_enabled = bool(source.get("LANGFUSE_PUBLIC_KEY") and source.get("LANGFUSE_SECRET_KEY"))
    return {
        "app": config.app_name,
        "version": config.app_version,
        "database": {
            "configured": bool(config.database_url),
        },
        "storage": {
            "backend": config.storage_backend,
            "root_configured": bool(config.storage_root),
        },
        "llm": {
            "provider": config.llm.provider,
            "model": config.llm.model or "default",
            "temperature": config.llm.temperature,
            "max_tokens": config.llm.max_tokens,
            "effort": config.llm.effort,
            "embedding_model": config.embedding_model,
            "embedding_dimensions": config.embedding_dimensions,
        },
        "limits": {
            "demo_max_mb": round(config.limits.max_bytes / (1024 * 1024), 2),
            "max_mb": round(config.limits.max_bytes / (1024 * 1024), 2),
            "auth_max_mb": config.auth_max_mb,
            "max_rows": config.limits.max_rows,
            "max_columns": config.limits.max_columns,
            "max_sheets": config.limits.max_sheets,
            "ttl_seconds": config.limits.ttl_seconds,
            "max_sessions": config.limits.max_sessions,
            "max_concurrent_duckdb": config.max_concurrent_duckdb,
            "rate_limit_per_minute": config.llm.rate_limit_per_minute,
            "daily_message_cap": config.llm.daily_message_cap,
        },
        "observability": {
            "langfuse_enabled": langfuse_enabled,
            "sentry_enabled": bool(source.get("SENTRY_DSN")),
            "capture_content": source.get("LANGFUSE_CAPTURE_CONTENT", "false").lower() == "true",
            "environment": source.get("LANGFUSE_TRACING_ENVIRONMENT", "local"),
        },
        "secrets": secrets_status,
    }
