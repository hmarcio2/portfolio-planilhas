"""Identificadores canônicos (URN), escopos IAM, contexto autenticado e estados A2A.

Camada de domínio puro: sem dependências de FastAPI, SQLAlchemy, DuckDB ou SDKs externos.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
URN_PREFIX = "urn:sheets:"


def validate_slug(value: str, *, field: str = "slug") -> str:
    """Valida e normaliza slug canônico (lowercase, ASCII alfanumérico, `-` e `_`, máx. 63 chars)."""
    cleaned = value.strip().lower()
    if not SLUG_PATTERN.fullmatch(cleaned):
        raise ValueError(
            f"{field} inválido: '{value}'. Use apenas letras minúsculas, números, '-' ou '_' (1..63 chars)."
        )
    return cleaned


@dataclass(frozen=True)
class DatasetURN:
    """Endereço lógico canônico: `urn:sheets:<tenant>:<project>:<dataset>` (ADR-015, RN-02)."""

    tenant_slug: str
    project_slug: str
    dataset_slug: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "tenant_slug", validate_slug(self.tenant_slug, field="tenant_slug"))
        object.__setattr__(self, "project_slug", validate_slug(self.project_slug, field="project_slug"))
        object.__setattr__(self, "dataset_slug", validate_slug(self.dataset_slug, field="dataset_slug"))

    def __str__(self) -> str:
        return f"{URN_PREFIX}{self.tenant_slug}:{self.project_slug}:{self.dataset_slug}"

    @classmethod
    def parse(cls, raw: str) -> DatasetURN:
        text = raw.strip()
        if not text.startswith(URN_PREFIX):
            raise ValueError(f"URN inválido: esperado prefixo '{URN_PREFIX}', recebido '{raw}'.")
        parts = text[len(URN_PREFIX) :].split(":")
        if len(parts) != 3:
            raise ValueError(
                f"URN inválido: esperado 'urn:sheets:<tenant>:<project>:<dataset>', recebido '{raw}'."
            )
        return cls(tenant_slug=parts[0], project_slug=parts[1], dataset_slug=parts[2])

    def storage_prefix(self, version: int) -> str:
        """Prefixo físico imutável no StoragePort (`tenants/{t}/projects/{p}/datasets/{d}/vN`)."""
        if version < 1:
            raise ValueError(f"Versão de dataset deve ser >= 1, recebido {version}.")
        return (
            f"tenants/{self.tenant_slug}/projects/{self.project_slug}/"
            f"datasets/{self.dataset_slug}/v{version}"
        )


class AuthScope(StrEnum):
    """Escopos granulares das API Keys de projeto (RF-01, RN-01)."""

    DATASETS_READ = "datasets:read"
    DATASETS_WRITE = "datasets:write"
    AGENT_QUERY = "agent:query"


ALL_SCOPES: frozenset[str] = frozenset(scope.value for scope in AuthScope)


@dataclass(frozen=True)
class AuthContext:
    """Identidade resolvida exclusivamente da API Key (nunca do body/query do cliente)."""

    tenant_id: UUID
    tenant_slug: str
    project_id: UUID
    project_slug: str
    key_id: UUID
    scopes: frozenset[str]
    daily_query_limit: int
    retention_days: int

    def has_scope(self, scope: str | AuthScope) -> bool:
        expected = scope.value if isinstance(scope, AuthScope) else scope
        return expected in self.scopes


class A2ATaskState(StrEnum):
    """Ciclo de vida padronizado de tarefas do protocolo Google A2A (RF-06)."""

    SUBMITTED = "submitted"
    WORKING = "working"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


TERMINAL_TASK_STATES: frozenset[A2ATaskState] = frozenset(
    {A2ATaskState.COMPLETED, A2ATaskState.FAILED, A2ATaskState.CANCELED}
)
