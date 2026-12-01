"""Testes do Modo Demo Efêmero `/api/v1/demo/*`, `/api/v1/feedback` e Web Playground v2.0 (TF-06 · T-12)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from app.core.config import AppConfig
from app.main import create_app
from portfolio_core import LLMChunk, LLMProvider, Settings, Span, Tracer, Usage


class _FixedSpan(Span):
    def __init__(self, trace_id: str):
        self._trace_id = trace_id

    @property
    def trace_id(self) -> str:
        return self._trace_id


class _DemoTracer(Tracer):
    enabled = True

    def __init__(self, trace_id: str = "d" * 32):
        self._trace_id = trace_id
        self.scores: list[dict] = []

    def start(self, name, *, session_id=None, input=None, metadata=None, tags=None):
        return _FixedSpan(self._trace_id)

    def score_trace(self, trace_id, name, value, *, data_type="NUMERIC", comment=None):
        self.scores.append({"trace_id": trace_id, "name": name, "value": value, "comment": comment})


class _EchoAnswerProvider(LLMProvider):
    async def stream(self, *, system, messages, tools=None, **kwargs):
        yield LLMChunk(text="Resumo concluído.")
        yield LLMChunk(done=True, usage=Usage(12, 6), stop_reason="end_turn")


@pytest.mark.asyncio
async def test_t12_demo_v1_routes_feedback_and_playground_html(tmp_path: Path):
    """T-12: /api/v1/demo/* funciona isolado sem Postgres, registra /api/v1/feedback e serve Playground v2.0."""
    tracer = _DemoTracer("f" * 32)
    cfg = AppConfig.from_env(
        settings=Settings(provider="echo"),
        env={"STORAGE_ROOT": str(tmp_path / "parquet")},
    )
    app = create_app(config=cfg, provider=_EchoAnswerProvider(), tracer=tracer)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Web Playground HTML serve modo Demo + modo API/A2A + link Agent Card
        r_ui = await client.get("/")
        assert r_ui.status_code == 200
        assert "Playground API / A2A" in r_ui.text
        assert "/.well-known/agent.json" in r_ui.text

        # Upload em /api/v1/demo/upload (sem API Key e sem DB!)
        up = await client.post(
            "/api/v1/demo/upload",
            files={"file": ("demo.csv", b"item,qtd\nCaneta,10\n", "text/csv")},
        )
        assert up.status_code == 200
        sid = up.json()["session_id"]

        # Chat SSE em /api/v1/demo/chat
        chat = await client.post(
            "/api/v1/demo/chat",
            json={"session_id": sid, "message": "Resumo?"},
        )
        assert chat.status_code == 200
        events = []
        for block in chat.text.strip().split("\n\n"):
            ev, data = "", ""
            for line in block.splitlines():
                if line.startswith("event: "):
                    ev = line[7:]
                elif line.startswith("data: "):
                    data = line[6:]
            if ev and data:
                events.append((ev, json.loads(data)))
        meta = next(d for k, d in events if k == "meta")
        assert meta["trace_id"] == "f" * 32

        # Feedback via /api/v1/feedback vinculado ao session_id
        fb = await client.post(
            "/api/v1/feedback",
            json={"session_id": sid, "trace_id": meta["trace_id"], "helpful": True, "comment": "Ótimo"},
        )
        assert fb.status_code == 200
        assert fb.json() == {"recorded": True}
        assert len(tracer.scores) == 1

        # Relatório .md e delete da sessão demo
        rep = await client.get(f"/api/v1/demo/sessions/{sid}/report.md")
        assert rep.status_code == 200
        assert "Resumo concluído." in rep.text

        dl = await client.delete(f"/api/v1/demo/sessions/{sid}")
        assert dl.status_code == 200
        assert dl.json() == {"deleted": True}
