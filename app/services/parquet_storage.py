"""Adaptadores de StoragePort (Filesystem local e S3/MinIO) e conversor CSV/XLSX → Parquet (DP-01)."""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

import duckdb

from app.domain.models import ColumnInfo, Limits, TableInfo, quote_ident
from app.services.storage import parse_upload


def _validate_rel_key(key: str) -> PurePosixPath:
    raw = key.strip().replace("\\", "/")
    if not raw or raw.startswith("/") or "\x00" in raw or ":" in raw:
        raise ValueError(f"Chave de storage inválida: '{key}'.")
    pure = PurePosixPath(raw)
    if any(part in ("", ".", "..") for part in pure.parts):
        raise ValueError(f"Chave de storage insegura (traversal bloqueado): '{key}'.")
    return pure


class LocalFileStorage:
    """Implementação padrão do `StoragePort` sobre volume montado no container (KVM 4)."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        rel = _validate_rel_key(key)
        target = (self.root / Path(*rel.parts)).resolve()
        if target != self.root and self.root not in target.parents:
            raise ValueError(f"Acesso fora da raiz de storage bloqueado: '{key}'.")
        return target

    async def put_bytes(self, key: str, data: bytes) -> int:
        def _write() -> int:
            target = self._resolve(key)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            return len(data)

        return await asyncio.to_thread(_write)

    async def get_bytes(self, key: str) -> bytes:
        def _read() -> bytes:
            target = self._resolve(key)
            if not target.is_file():
                raise FileNotFoundError(key)
            return target.read_bytes()

        return await asyncio.to_thread(_read)

    async def exists(self, key: str) -> bool:
        def _exists() -> bool:
            return self._resolve(key).is_file()

        return await asyncio.to_thread(_exists)

    async def list_prefix(self, prefix: str) -> list[str]:
        def _list() -> list[str]:
            base = self._resolve(prefix)
            if not base.exists():
                return []
            if base.is_file():
                return [base.relative_to(self.root).as_posix()]
            return sorted(
                p.relative_to(self.root).as_posix()
                for p in base.rglob("*")
                if p.is_file()
            )

        return await asyncio.to_thread(_list)

    async def delete_prefix(self, prefix: str) -> int:
        def _delete() -> int:
            base = self._resolve(prefix)
            if not base.exists():
                return 0
            if base.is_file():
                base.unlink(missing_ok=True)
                return 1
            count = sum(1 for p in base.rglob("*") if p.is_file())
            shutil.rmtree(base, ignore_errors=True)
            return count

        return await asyncio.to_thread(_delete)

    async def health_check(self) -> bool:
        def _check() -> bool:
            try:
                self.root.mkdir(parents=True, exist_ok=True)
                return os.access(self.root, os.W_OK)
            except OSError:
                return False

        return await asyncio.to_thread(_check)


class S3Storage:
    """Adaptador opcional do `StoragePort` para MinIO / S3 (habilitado via STORAGE_BACKEND=s3)."""

    def __init__(
        self,
        *,
        bucket: str,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        region_name: str = "us-east-1",
    ) -> None:
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("boto3 não está instalado; instale boto3 para usar STORAGE_BACKEND=s3.") from exc
        self._bucket = bucket
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region_name,
        )

    async def put_bytes(self, key: str, data: bytes) -> int:
        clean = _validate_rel_key(key).as_posix()
        await asyncio.to_thread(self._client.put_object, Bucket=self._bucket, Key=clean, Body=data)
        return len(data)

    async def get_bytes(self, key: str) -> bytes:
        clean = _validate_rel_key(key).as_posix()

        def _get() -> bytes:
            obj = self._client.get_object(Bucket=self._bucket, Key=clean)
            return obj["Body"].read()

        return await asyncio.to_thread(_get)

    async def exists(self, key: str) -> bool:
        clean = _validate_rel_key(key).as_posix()

        def _head() -> bool:
            try:
                self._client.head_object(Bucket=self._bucket, Key=clean)
                return True
            except Exception:
                return False

        return await asyncio.to_thread(_head)

    async def list_prefix(self, prefix: str) -> list[str]:
        clean = _validate_rel_key(prefix).as_posix().rstrip("/") + "/"

        def _list() -> list[str]:
            resp = self._client.list_objects_v2(Bucket=self._bucket, Prefix=clean)
            return sorted(item["Key"] for item in resp.get("Contents", []))

        return await asyncio.to_thread(_list)

    async def delete_prefix(self, prefix: str) -> int:
        keys = await self.list_prefix(prefix)
        if not keys:
            return 0
        await asyncio.to_thread(
            self._client.delete_objects,
            Bucket=self._bucket,
            Delete={"Objects": [{"Key": k} for k in keys]},
        )
        return len(keys)

    async def health_check(self) -> bool:
        def _head() -> bool:
            try:
                self._client.head_bucket(Bucket=self._bucket)
                return True
            except Exception:
                return False

        return await asyncio.to_thread(_head)


def convert_spreadsheet_to_parquets(
    filename: str,
    data: bytes,
    limits: Limits,
) -> tuple[dict[str, bytes], list[TableInfo]]:
    """Valida CSV/XLSX (DP-01), converte cada aba em Parquet (ZSTD) e retorna bytes + esquema."""
    frames = parse_upload(filename, data, limits)
    parquet_map: dict[str, bytes] = {}
    tables: list[TableInfo] = []

    with tempfile.TemporaryDirectory(prefix="dp01_") as tmpdir:
        tmp_path = Path(tmpdir)
        conn = duckdb.connect(":memory:")
        try:
            conn.execute("SET memory_limit='512MB'")
            conn.execute("SET threads=2")
            for name, df in frames.items():
                pq_path = tmp_path / f"{name}.parquet"
                lit = str(pq_path).replace("'", "''")
                conn.register("df", df)
                conn.execute(f"COPY df TO '{lit}' (FORMAT PARQUET, COMPRESSION ZSTD)")
                conn.unregister("df")
                conn.execute(
                    f"CREATE OR REPLACE TABLE {quote_ident(name)} AS SELECT * FROM read_parquet('{lit}')"
                )
                rows = int(conn.execute(f"SELECT count(*) FROM {quote_ident(name)}").fetchone()[0])
                cols = conn.execute(f"DESCRIBE {quote_ident(name)}").fetchall()
                tables.append(TableInfo(name=name, rows=rows, columns=tuple(ColumnInfo(c[0], c[1]) for c in cols)))
                parquet_map[name] = pq_path.read_bytes()
        finally:
            conn.close()

    return parquet_map, tables
