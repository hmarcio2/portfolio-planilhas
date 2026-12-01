"""Motor analítico DuckDB Sandbox Multi-Dataset (`QueryEnginePort` · TF-04 · ADR-015, QAS-02)."""

from __future__ import annotations

import asyncio
import re
import shutil
import tempfile
import time
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path

import duckdb

from app.domain.models import ColumnInfo, Dataset, TableInfo, quote_ident
from app.domain.ports import DatasetMount, StoragePort
from app.domain.sql_guard import QueryResult, run_query, validate

_SAFE_IDENT_RE = re.compile(r"[^a-z0-9_]+")


def _sql_ident(raw: str) -> str:
    cleaned = _SAFE_IDENT_RE.sub("_", raw.strip().lower()).strip("_")
    if not cleaned:
        cleaned = "t"
    if cleaned[0].isdigit():
        cleaned = "t_" + cleaned
    return cleaned[:60]


def _mount_table_name(mount: DatasetMount, table_name: str, *, multi_dataset: bool) -> str:
    """Nomes canônicos: tabela pura para 1 dataset; `<dataset_slug>__<table_name>` para multi-dataset JOIN."""
    clean_table = _sql_ident(table_name)
    if not multi_dataset:
        return clean_table
    clean_ds = _sql_ident(mount.urn.dataset_slug)
    return f"{clean_ds}__{clean_table}"[:63]


class DuckDBSandboxEngine:
    """Implementa `QueryEnginePort` com isolamento de Parquets, JOIN multi-dataset, 4 travas SQL e semáforo."""

    def __init__(
        self,
        storage: StoragePort,
        *,
        max_concurrent: int = 2,
        memory_limit: str = "512MB",
        threads: int = 2,
    ) -> None:
        self._storage = storage
        self._semaphore = asyncio.Semaphore(max(1, max_concurrent))
        self._memory_limit = memory_limit
        self._threads = threads

    def validate_sql(self, sql: str) -> str:
        return validate(sql)

    async def _build_locked_dataset(self, mounts: Sequence[DatasetMount]) -> Dataset:
        if not mounts:
            raise ValueError("Informe ao menos 1 dataset para montar no DuckDB.")
        if len(mounts) > 5:
            raise ValueError("Limite máximo de 5 datasets simultâneos excedido.")

        multi = len(mounts) > 1
        workdir = Path(tempfile.mkdtemp(prefix="duckdb_sandbox_"))
        files_to_load: list[tuple[str, Path]] = []

        try:
            seen_names: dict[str, int] = {}
            for mount in mounts:
                keys = await self._storage.list_prefix(mount.storage_prefix)
                parquet_keys = [k for k in keys if k.endswith(".parquet")]
                for key in parquet_keys:
                    stem = Path(key).stem
                    base_name = _mount_table_name(mount, stem, multi_dataset=multi)
                    count = seen_names.get(base_name, 0)
                    seen_names[base_name] = count + 1
                    final_name = base_name if count == 0 else f"{base_name}_{count + 1}"

                    data = await self._storage.get_bytes(key)
                    local_pq = workdir / f"{final_name}.parquet"
                    await asyncio.to_thread(local_pq.write_bytes, data)
                    files_to_load.append((final_name, local_pq))

            if not files_to_load:
                raise ValueError("Nenhum arquivo Parquet encontrado nos datasets selecionados.")

            def _create_conn() -> tuple[duckdb.DuckDBPyConnection, list[TableInfo]]:
                conn = duckdb.connect(":memory:")
                try:
                    conn.execute(f"SET memory_limit='{self._memory_limit}'")
                    conn.execute(f"SET threads={self._threads}")
                    tables: list[TableInfo] = []
                    for tbl_name, pq_path in files_to_load:
                        lit = str(pq_path).replace("'", "''")
                        conn.execute(
                            f"CREATE TABLE {quote_ident(tbl_name)} AS SELECT * FROM read_parquet('{lit}')"
                        )
                        rows = int(conn.execute(f"SELECT count(*) FROM {quote_ident(tbl_name)}").fetchone()[0])
                        cols = conn.execute(f"DESCRIBE {quote_ident(tbl_name)}").fetchall()
                        tables.append(
                            TableInfo(tbl_name, rows, tuple(ColumnInfo(c[0], c[1]) for c in cols))
                        )

                    # 4 camadas de trava: sem extensões externas, sem filesystem/rede, config bloqueada.
                    conn.execute("SET autoinstall_known_extensions=false")
                    conn.execute("SET autoload_known_extensions=false")
                    conn.execute("SET enable_external_access=false")
                    conn.execute("SET lock_configuration=true")
                    return conn, tables
                except Exception:
                    conn.close()
                    raise

            conn, tables = await asyncio.to_thread(_create_conn)
            now = time.monotonic()
            label = ", ".join(str(m.urn) for m in mounts)
            return Dataset(
                session_id=f"multi_{len(mounts)}",
                filename=label,
                path=workdir,
                conn=conn,
                tables=tables,
                created=now,
                last_used=now,
            )
        except Exception:
            shutil.rmtree(workdir, ignore_errors=True)
            raise

    @asynccontextmanager
    async def mount_session(self, mounts: Sequence[DatasetMount]) -> AsyncIterator[Dataset]:
        """Monta 1..5 datasets em um DuckDB isolado e travado, sob semáforo de concorrência."""
        async with self._semaphore:
            dataset = await self._build_locked_dataset(mounts)
            try:
                yield dataset
            finally:
                await asyncio.to_thread(dataset.close)

    async def describe_tables(self, mounts: Sequence[DatasetMount]) -> list[TableInfo]:
        async with self.mount_session(mounts) as dataset:
            return list(dataset.tables)

    async def execute_sql(
        self,
        mounts: Sequence[DatasetMount],
        sql: str,
        *,
        max_rows: int = 100,
        timeout_s: float = 10.0,
    ) -> QueryResult:
        async with self.mount_session(mounts) as dataset:
            return await asyncio.to_thread(
                run_query,
                dataset.conn,
                sql,
                max_rows=max_rows,
                timeout=timeout_s,
            )
