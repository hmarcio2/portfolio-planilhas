"""Shim de compatibilidade: re-exporta app/domain/sql_guard.py."""

from app.domain.sql_guard import MAX_CELL_CHARS, QueryResult, SQLRejected, jsonable, run_query, validate

__all__ = ["MAX_CELL_CHARS", "QueryResult", "SQLRejected", "jsonable", "run_query", "validate"]
