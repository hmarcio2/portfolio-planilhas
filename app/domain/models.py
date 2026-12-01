"""Entidades e exceções puras do domínio analítico de planilhas."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class UploadError(ValueError):
    """Arquivo recusado; a mensagem é mostrada ao usuário."""


class StoreFull(RuntimeError):
    """Limite de sessões simultâneas atingido."""


@dataclass(frozen=True)
class Limits:
    max_bytes: int = 5 * 1024 * 1024
    max_rows: int = 200_000
    max_columns: int = 100
    max_sheets: int = 5
    ttl_seconds: float = 1800
    max_sessions: int = 30


@dataclass(frozen=True)
class ColumnInfo:
    name: str
    type: str


@dataclass(frozen=True)
class TableInfo:
    name: str
    rows: int
    columns: tuple[ColumnInfo, ...]

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "rows": self.rows,
            "columns": [{"name": c.name, "type": c.type} for c in self.columns],
        }


@dataclass
class Dataset:
    session_id: str
    filename: str
    path: Path
    conn: Any  # duckdb.DuckDBPyConnection
    tables: list[TableInfo]
    created: float
    last_used: float
    last_result: object | None = None  # QueryResult mais recente (usado por make_chart)
    report: list[dict] = field(default_factory=list)

    def table(self, name: str) -> TableInfo | None:
        return next((t for t in self.tables if t.name == name), None)

    def schema_text(self) -> str:
        lines = []
        for t in self.tables:
            cols = ", ".join(f"{c.name} {c.type}" for c in t.columns)
            lines.append(f"- {t.name} ({t.rows} linhas): {cols}")
        return "\n".join(lines)

    def close(self) -> None:
        try:
            self.conn.close()
        finally:
            shutil.rmtree(self.path, ignore_errors=True)


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'
