"""DeclarativeBase, convenção de nomes e gerador UUIDv7 compatível com Python 3.11+."""

from __future__ import annotations

import os
import time
import uuid

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

EMBEDDING_DIMENSIONS = 768

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def new_uuid7() -> uuid.UUID:
    """Gera UUIDv7 (RFC 9562) ordenado no tempo; usa stdlib no Python 3.14+ com fallback para 3.11-3.13."""
    native = getattr(uuid, "uuid7", None)
    if callable(native):
        return native()
    ts_ms = time.time_ns() // 1_000_000
    rand = int.from_bytes(os.urandom(10), "big")
    value = (ts_ms & ((1 << 48) - 1)) << 80
    value |= 0x7 << 76
    value |= (rand >> 68) << 64
    value |= 0b10 << 62
    value |= rand & ((1 << 62) - 1)
    return uuid.UUID(int=value)


class Base(DeclarativeBase):
    """Base declarativa única do banco `db_planilhas`."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
