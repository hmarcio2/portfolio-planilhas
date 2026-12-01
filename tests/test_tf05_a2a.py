"""Testes do protocolo Google Agent2Agent (A2A · TF-05 · T-08, T-09)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from app.core.config import AppConfig
from app.domain import A2ATaskState
from app.infrastructure.db.catalog_repo import InMemoryCatalogRepository
from app.infrastructure.db.conversation_repo import InMemoryConversationRepository
from app.infrastructure.db.task_repo import InMemoryTaskRepository
from app.infrastructure.db.tenancy_repo import InMemoryTenancyRepository
from app.infrastructure.db.vector_repo import InMemoryVectorCatalogRepository
from app.main import create_app
from app.services.embeddings import DeterministicHashEmbedding
from app.services.parquet_storage import LocalFileStorage
from portfolio_core import LLMChunk, LLMProvider, Settings, ToolUse, Usage


class _A2ASqlProvider(LLMProvider):
    async def stream(self, *, system, messages, tools=None, **kwargs):
        has_result = any(
            isinstance(m.get("content"), list)
            and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in m["content"])
            for m in messages
        )
        if not has_result:
            tu = ToolUse(id="tc_a2a", name="run_sql", input={"query": "SELECT SUM(receita) AS total FROM vendas"})
            yield LLMChunk(
                done=True,
                tool_uses=[tu],
                content=[{"type": "tool_use", "id": tu.id, "name": tu.name, "input": tu.input}],
                usage=Usage(80, 20),
                stop_reason="tool_use",
            )
        else:
            yield LLMChunk(text="A receita total verificada foi ")
            yield LLMChunk(text="4750.")
            yield LLMChunk(done=True, usage=Usage(110, 30), stop_reason="end_turn")


async def _make_a2a_app(tmp_path: Path):
    tenancy = InMemoryTenancyRepository()
    catalog = InMemoryCatalogRepository()
    vectors = InMemoryVectorCatalogRepository(catalog)
    convs = InMemoryConversationRepository()
    tasks = InMemoryTaskRepository()
    storage = LocalFileStorage(tmp_path / "parquet")
    embeddings = DeterministicHashEmbedding(dimensions=768)
    cfg = AppConfig.from_env(
        settings=Settings(provider="echo"),
        env={"ADMIN_API_KEY": "adm_a2a", "STORAGE_ROOT": str(tmp_path / "parquet")},
    )
    app = create_app(
        config=cfg,
        provider=_A2ASqlProvider(),
        storage=storage,
        embeddings=embeddings,
        tenancy_repo=tenancy,
        catalog_repo=catalog,
        vector_repo=vectors,
        conversation_repo=convs,
        task_repo=tasks,
    )
    boot_a = await app.state.container.tenancy_uc.bootstrap(tenant_slug="acme", project_slug="vendas")
    boot_b = await app.state.container.tenancy_uc.bootstrap(tenant_slug="other", project_slug="priv")
    return app, tasks, boot_a["api_key"]["secret"], boot_b["api_key"]["secret"]


@pytest.mark.asyncio
async def test_t08_agent_card_public_contract(tmp_path: Path):
    """T-08: GET /.well-known/agent.json retorna Agent Card válido declarando URL /a2a, auth e 3 skills."""
    app, _, _, _ = await _make_a2a_app(tmp_path)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://planilhas.test") as client:
        res = await client.get("/.well-known/agent.json")
        assert res.status_code == 200
        card = res.json()
        assert card["url"] == "http://planilhas.test/a2a"
        assert card["capabilities"]["streaming"] is True
        assert card["securitySchemes"]["apiKey"]["name"] == "X-API-Key"
        skill_ids = {s["id"] for s in card["skills"]}
        assert skill_ids == {"analyze_dataset", "describe_schema", "generate_chart_spec"}


@pytest.mark.asyncio
async def test_t09_a2a_send_stream_get_cancel_and_cross_tenant_protection(tmp_path: Path):
    """T-09: message/send, message/stream, tasks/get, tasks/cancel, Artifacts estruturados e isolamento."""
    app, tasks_repo, key_a, key_b = await _make_a2a_app(tmp_path)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://planilhas.test") as client:
        up = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key_a},
            data={"slug": "vendas", "description": "Receita por produto"},
            files={"file": ("vendas.csv", b"produto,receita\nA,3000\nB,1750\n", "text/csv")},
        )
        assert up.status_code == 201
        urn = up.json()["urn"]

        # 1) message/send -> Task completed + 2 Artifacts (answer + analysis_metadata)
        rpc_send = {
            "jsonrpc": "2.0",
            "id": "rpc-1",
            "method": "message/send",
            "params": {
                "message": {
                    "role": "user",
                    "contextId": "ctx-001",
                    "parts": [{"kind": "text", "text": "Qual a receita total?"}],
                },
                "metadata": {"urns": [urn]},
            },
        }
        r_send = await client.post("/a2a", headers={"X-API-Key": key_a, "X-Request-ID": "req_a2a_1"}, json=rpc_send)
        assert r_send.status_code == 200
        task = r_send.json()["result"]
        assert task["status"]["state"] == "completed"
        assert task["contextId"] == "ctx-001"
        art_map = {a["name"]: a for a in task["artifacts"]}
        assert "4750" in art_map["answer"]["parts"][0]["text"]
        meta = art_map["analysis_metadata"]["parts"][0]["data"]
        assert meta["datasets_used"] == [urn]
        assert meta["grounding"]["verified"] is True
        assert meta["request_id"] == "req_a2a_1"
        task_id = task["id"]

        # 2) tasks/get do mesmo projeto -> retorna Task completa
        r_get = await client.post(
            "/a2a",
            headers={"X-API-Key": key_a},
            json={"jsonrpc": "2.0", "id": "rpc-2", "method": "tasks/get", "params": {"id": task_id}},
        )
        assert r_get.status_code == 200
        assert r_get.json()["result"]["id"] == task_id

        # 3) Cross-tenant tasks/get -> erro JSON-RPC -32001 TASK_NOT_FOUND
        r_cross = await client.post(
            "/a2a",
            headers={"X-API-Key": key_b},
            json={"jsonrpc": "2.0", "id": "rpc-3", "method": "tasks/get", "params": {"id": task_id}},
        )
        assert r_cross.json()["error"]["code"] == -32001
        assert r_cross.json()["error"]["data"]["code"] == "TASK_NOT_FOUND"

        # 4) tasks/cancel numa task já completed -> -32002 TASK_NOT_CANCELABLE
        r_cancel_done = await client.post(
            "/a2a",
            headers={"X-API-Key": key_a},
            json={"jsonrpc": "2.0", "id": "rpc-4", "method": "tasks/cancel", "params": {"id": task_id}},
        )
        assert r_cancel_done.json()["error"]["code"] == -32002
        assert r_cancel_done.json()["error"]["data"]["code"] == "TASK_NOT_CANCELABLE"

        # 5) tasks/cancel numa task working -> transição para canceled
        ctx_a = await app.state.container.tenancy_uc.authenticate(key_a)
        open_task = await tasks_repo.create_task(
            project_id=ctx_a.project_id,
            context_id="ctx-open",
            request_payload={"message": {}},
            state=A2ATaskState.WORKING,
        )
        r_cancel_ok = await client.post(
            "/a2a",
            headers={"X-API-Key": key_a},
            json={"jsonrpc": "2.0", "id": "rpc-5", "method": "tasks/cancel", "params": {"id": str(open_task["id"])}},
        )
        assert r_cancel_ok.json()["result"]["status"]["state"] == "canceled"

        # 6) message/stream -> SSE JSON-RPC com status-update e artifact-update
        r_stream = await client.post(
            "/a2a",
            headers={"X-API-Key": key_a},
            json={
                "jsonrpc": "2.0",
                "id": "rpc-6",
                "method": "message/stream",
                "params": {
                    "message": {
                        "role": "user",
                        "parts": [{"kind": "text", "text": "Qual a receita?"}],
                    },
                    "metadata": {"urns": [urn]},
                },
            },
        )
        assert r_stream.status_code == 200
        frames = [
            json.loads(line[6:])
            for line in r_stream.text.splitlines()
            if line.startswith("data: ")
        ]
        kinds = [f["result"]["kind"] for f in frames]
        assert "status-update" in kinds
        assert "artifact-update" in kinds
        assert frames[-1]["result"]["status"]["state"] == "completed"
        assert frames[-1]["result"]["final"] is True
