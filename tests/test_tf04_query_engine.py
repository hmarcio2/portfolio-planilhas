"""Testes do DuckDB Sandbox Multi-Dataset, JOIN, 4 travas SQL e /api/v1/query (TF-04 · T-05, T-06, T-07)."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

import httpx
import pytest

from app.core.config import AppConfig
from app.domain import SQLRejected
from app.infrastructure.db.catalog_repo import InMemoryCatalogRepository
from app.infrastructure.db.conversation_repo import InMemoryConversationRepository
from app.infrastructure.db.tenancy_repo import InMemoryTenancyRepository
from app.infrastructure.db.vector_repo import InMemoryVectorCatalogRepository
from app.main import create_app
from app.services.embeddings import DeterministicHashEmbedding
from app.services.parquet_storage import LocalFileStorage
from portfolio_core import LLMChunk, LLMProvider, Settings, ToolUse, Usage


class _JoinAgentProvider(LLMProvider):
    """Provider determinístico que executa SQL JOIN real sobre as tabelas montadas e responde ancorado."""

    def __init__(self, sql: str, answer_template: str):
        self._sql = sql
        self._answer_template = answer_template

    async def stream(self, *, system, messages, tools=None, **kwargs):
        has_tool_result = any(
            isinstance(m.get("content"), list)
            and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in m["content"])
            for m in messages
        )
        if not has_tool_result:
            tu = ToolUse(id="tc_1", name="run_sql", input={"query": self._sql})
            yield LLMChunk(
                done=True,
                tool_uses=[tu],
                content=[{"type": "tool_use", "id": tu.id, "name": tu.name, "input": tu.input}],
                usage=Usage(120, 40),
                stop_reason="tool_use",
            )
        else:
            yield LLMChunk(text=self._answer_template)
            yield LLMChunk(done=True, usage=Usage(180, 60), stop_reason="end_turn")


def _parse_sse(body: str) -> list[tuple[str, dict]]:
    out = []
    for block in body.strip().split("\n\n"):
        if not block.strip():
            continue
        ev, data = "", ""
        for line in block.splitlines():
            if line.startswith("event: "):
                ev = line[7:]
            elif line.startswith("data: "):
                data = line[6:]
        out.append((ev, json.loads(data)))
    return out


async def _bootstrap_env(tmp_path: Path, provider: LLMProvider):
    tenancy = InMemoryTenancyRepository()
    catalog = InMemoryCatalogRepository()
    vectors = InMemoryVectorCatalogRepository(catalog)
    convs = InMemoryConversationRepository()
    storage = LocalFileStorage(tmp_path / "parquet")
    embeddings = DeterministicHashEmbedding(dimensions=768)
    cfg = AppConfig.from_env(
        settings=Settings(provider="echo"),
        env={"ADMIN_API_KEY": "adm_tf04", "STORAGE_ROOT": str(tmp_path / "parquet")},
    )
    app = create_app(
        config=cfg,
        provider=provider,
        storage=storage,
        embeddings=embeddings,
        tenancy_repo=tenancy,
        catalog_repo=catalog,
        vector_repo=vectors,
        conversation_repo=convs,
    )
    boot = await app.state.container.tenancy_uc.bootstrap(tenant_slug="acme", project_slug="bi")
    return app, boot["api_key"]["secret"]


@pytest.mark.asyncio
async def test_t05_duckdb_sandbox_multi_dataset_join_and_adversarial_sql(tmp_path: Path):
    """T-05: JOIN entre 2 datasets funciona com prefixo `dataset__tabela` e bloqueia SQL adversarial."""
    provider = _JoinAgentProvider("SELECT 1", "OK")
    app, key = await _bootstrap_env(tmp_path, provider)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r_v = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key},
            data={"slug": "vendas", "description": "Pedidos de venda por cliente"},
            files={"file": ("vendas.csv", b"cliente_id,valor\n1,1200\n2,3500\n1,800\n", "text/csv")},
        )
        r_c = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key},
            data={"slug": "clientes", "description": "Cadastro de clientes e segmentos"},
            files={"file": ("clientes.csv", b"id,nome,segmento\n1,Alpha,Enterprise\n2,Beta,SMB\n", "text/csv")},
        )
        assert r_v.status_code == 201 and r_c.status_code == 201

    ctx = await app.state.container.tenancy_uc.authenticate(key)
    mounts = await app.state.container.ingestion_uc.resolve_mounts(
        ctx,
        question="join vendas clientes",
        dataset_ids=[UUID(r_v.json()["dataset_id"]), UUID(r_c.json()["dataset_id"])],
    )
    engine = app.state.container.query_engine

    # JOIN real entre os dois datasets prefixados
    join_sql = (
        "SELECT c.nome, SUM(v.valor) AS total "
        "FROM vendas__vendas v JOIN clientes__clientes c ON v.cliente_id = c.id "
        "GROUP BY c.nome ORDER BY total DESC"
    )
    res = await engine.execute_sql(mounts, join_sql)
    assert res.columns == ["nome", "total"]
    assert res.rows == [["Beta", 3500], ["Alpha", 2000]]

    # Suíte adversarial (4 camadas de bloqueio)
    for evil_sql in (
        "DROP TABLE vendas__vendas",
        "SELECT 1; DROP TABLE vendas__vendas",
        "COPY (SELECT 1) TO '/tmp/pwn.csv'",
        "SELECT * FROM read_csv_auto('/etc/passwd')",
        "INSTALL httpfs",
        "SET enable_external_access = true",
        "ATTACH 'evil.db' AS e",
    ):
        with pytest.raises(SQLRejected):
            await engine.execute_sql(mounts, evil_sql)


@pytest.mark.asyncio
async def test_t06_and_t07_query_rest_json_sse_join_discovery_and_report(tmp_path: Path):
    """T-06 + T-07: /api/v1/query JSON/SSE com JOIN multi-dataset, descoberta pgvector e relatório .md."""
    sql_join = (
        "SELECT c.segmento, SUM(v.valor) AS total "
        "FROM vendas__vendas v JOIN clientes__clientes c ON v.cliente_id = c.id "
        "GROUP BY c.segmento ORDER BY total DESC"
    )
    provider = _JoinAgentProvider(sql_join, "O segmento SMB somou 3500 e Enterprise somou 2000.")
    app, key = await _bootstrap_env(tmp_path, provider)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r_v = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key},
            data={"slug": "vendas", "description": "Vendas e faturamento por cliente"},
            files={"file": ("vendas.csv", b"cliente_id,valor\n1,1200\n2,3500\n1,800\n", "text/csv")},
        )
        r_c = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key},
            data={"slug": "clientes", "description": "Clientes e segmentos comerciais"},
            files={"file": ("clientes.csv", b"id,nome,segmento\n1,Alpha,Enterprise\n2,Beta,SMB\n", "text/csv")},
        )
        did_v, did_c = r_v.json()["dataset_id"], r_c.json()["dataset_id"]

        # 1) Consulta JSON explícita com 2 datasets (JOIN)
        rq = await client.post(
            "/api/v1/query",
            headers={"X-API-Key": key, "X-Request-ID": "req_join_1"},
            json={
                "question": "Qual o total vendido por segmento?",
                "dataset_ids": [did_v, did_c],
                "stream": False,
            },
        )
        assert rq.status_code == 200
        body = rq.json()
        assert "3500" in body["answer"] and "2000" in body["answer"]
        assert body["grounding"]["verified"] is True
        assert body["datasets_used"] == [
            "urn:sheets:acme:bi:vendas",
            "urn:sheets:acme:bi:clientes",
        ]
        assert len(body["queries"]) == 1
        assert body["request_id"] == "req_join_1"
        cid = body["conversation_id"]

        # 2) Relatório Markdown da conversa
        r_rep = await client.get(f"/api/v1/conversations/{cid}/report.md", headers={"X-API-Key": key})
        assert r_rep.status_code == 200
        assert "urn:sheets:acme:bi:vendas" in r_rep.text
        assert "SELECT c.segmento" in r_rep.text

        # 3) Consulta SSE com descoberta automática via pgvector (sem passar dataset_ids!)
        r_sse = await client.post(
            "/api/v1/query",
            headers={"X-API-Key": key},
            json={
                "question": "Qual o faturamento de vendas por segmento de clientes?",
                "stream": True,
                "max_datasets": 2,
            },
        )
        assert r_sse.status_code == 200
        events = _parse_sse(r_sse.text)
        kinds = [k for k, _ in events]
        assert "meta" in kinds and "datasets" in kinds and "done" in kinds
        done_ev = next(d for k, d in events if k == "done")
        assert len(done_ev["datasets_used"]) == 2
