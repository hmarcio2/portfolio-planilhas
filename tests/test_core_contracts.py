"""Testes dos novos contratos do template v3.0: config/fingerprint, error_id/request_id, feedback e eval N×."""

from __future__ import annotations

import json

import httpx
import pytest

from app.agents.sheets_analyst import describe_agent
from app.core.config import AppConfig, config_fingerprint, mask_secret
from app.main import create_app
from evaluation.run_eval import estimate_cost_usd, percentile, summarize_results
from portfolio_core import LLMChunk, LLMError, LLMProvider, Settings, Span, Tracer, Usage


class _FixedSpan(Span):
    def __init__(self, trace_id: str):
        self._trace_id = trace_id

    @property
    def trace_id(self) -> str:
        return self._trace_id


class _FeedbackTracer(Tracer):
    enabled = True

    def __init__(self, trace_id: str = "a" * 32):
        self._trace_id = trace_id
        self.trace_scores: list[dict] = []

    def start(self, name, *, session_id=None, input=None, metadata=None, tags=None):
        return _FixedSpan(self._trace_id)

    def score_trace(self, trace_id, name, value, *, data_type="NUMERIC", comment=None):
        self.trace_scores.append(
            {"trace_id": trace_id, "name": name, "value": value, "data_type": data_type, "comment": comment}
        )


class _SimpleProvider(LLMProvider):
    async def stream(self, *, system, messages, tools=None, **kwargs):
        yield LLMChunk(text="Total de 10.")
        yield LLMChunk(done=True, usage=Usage(10, 5), stop_reason="end_turn")


class _FailingProvider(LLMProvider):
    async def stream(self, *, system, messages, tools=None, **kwargs):
        raise LLMError("cota 429")
        yield  # pragma: no cover


def _parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        if not block.strip():
            continue
        ev, data = "", ""
        for line in block.splitlines():
            if line.startswith("event: "):
                ev = line[7:]
            elif line.startswith("data: "):
                data = line[6:]
        events.append((ev, json.loads(data)))
    return events


def test_mask_secret_and_fingerprint_never_leak_real_keys():
    """T-09: config_fingerprint nunca imprime o valor real de nenhum segredo."""
    secret_google = "AIzaSy-SEGREDO-REAL-NAO-VAZAR-12345"
    secret_lf = "sk-lf-SEGREDO-LANGFUSE-99999"
    env = {
        "GOOGLE_API_KEY": secret_google,
        "LANGFUSE_PUBLIC_KEY": "pk-lf-abc",
        "LANGFUSE_SECRET_KEY": secret_lf,
        "PORTFOLIO_SHEETS_MAX_MB": "5",
    }
    cfg = AppConfig.from_env(settings=Settings(provider="echo"), env=env)
    fp = config_fingerprint(cfg, env=env)
    serialized = json.dumps(fp, ensure_ascii=False)

    assert secret_google not in serialized
    assert secret_lf not in serialized
    assert fp["secrets"]["GOOGLE_API_KEY"] == f"definida (len={len(secret_google)})"
    assert fp["secrets"]["OPENAI_API_KEY"] == "ausente"
    assert fp["observability"]["langfuse_enabled"] is True
    assert mask_secret("") == "ausente"


def test_describe_agent_public_contract():
    meta = describe_agent()
    assert meta["id"] == "AGT-01"
    assert set(meta["tools"]) == {"describe_table", "run_sql", "make_chart"}


@pytest.mark.asyncio
async def test_request_id_and_standardized_errors_on_http_and_500():
    """T-07: X-Request-ID em todas as respostas e 500 com error_id sem vazar stacktrace."""
    app = create_app(settings=Settings(provider="echo"))

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r_health = await client.get("/health", headers={"X-Request-ID": "req_custom_1234"})
        assert r_health.status_code == 200
        assert r_health.headers["X-Request-ID"] == "req_custom_1234"
        assert r_health.json()["agent"] == "AGT-01"

        r_404 = await client.get("/sessions/inexistente/report.md")
        assert r_404.status_code == 404
        body_404 = r_404.json()
        assert body_404["code"] == "SESSION_NOT_FOUND"
        assert body_404["error_id"].startswith("err_")
        assert body_404["request_id"] == r_404.headers["X-Request-ID"]

        # Força exceção inesperada numa rota real para validar o handler global 500
        def _boom(_sid):
            raise RuntimeError("detalhe interno secreto com caminho /srv/segredo.py")

        app.state.container.store.get = _boom  # type: ignore[method-assign]
        r_500 = await client.get("/sessions/qualquer/report.md")
        assert r_500.status_code == 500
        body_500 = r_500.json()
        assert body_500["code"] == "INTERNAL_ERROR"
        assert body_500["error_id"].startswith("err_")
        assert "/srv/segredo.py" not in json.dumps(body_500)
        assert "RuntimeError" not in json.dumps(body_500)


@pytest.mark.asyncio
async def test_sse_error_includes_error_id_and_request_id():
    """T-07 (stream): erro de LLM no meio do stream emite evento error com error_id e code."""
    app = create_app(settings=Settings(provider="echo"), provider=_FailingProvider())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        up = await client.post("/upload", files={"file": ("vendas.csv", b"item,valor\nA,10\n", "text/csv")})
        sid = up.json()["session_id"]

        res = await client.post(
            "/chat",
            json={"session_id": sid, "message": "Qual o total?"},
            headers={"X-Request-ID": "req_sse_9999"},
        )
        assert res.status_code == 200
        events = _parse_sse(res.text)
        err_events = [d for ev, d in events if ev == "error"]
        assert len(err_events) == 1
        assert err_events[0]["code"] == "LLM_UNAVAILABLE"
        assert err_events[0]["error_id"].startswith("err_")
        assert err_events[0]["request_id"] == "req_sse_9999"


@pytest.mark.asyncio
async def test_feedback_endpoint_bound_to_session_trace_id():
    """T-08: POST /feedback aceita apenas trace_id emitido para aquela sessão e grava score."""
    tracer = _FeedbackTracer(trace_id="c" * 32)
    app = create_app(settings=Settings(provider="echo"), provider=_SimpleProvider(), tracer=tracer)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        up = await client.post("/upload", files={"file": ("vendas.csv", b"item,valor\nA,10\n", "text/csv")})
        sid = up.json()["session_id"]

        res = await client.post("/chat", json={"session_id": sid, "message": "Resumo?"})
        events = _parse_sse(res.text)
        meta = next(d for ev, d in events if ev == "meta")
        trace_id = meta["trace_id"]
        assert trace_id == "c" * 32

        bad = await client.post(
            "/feedback",
            json={"session_id": "outra-sessao", "trace_id": trace_id, "helpful": True},
        )
        assert bad.status_code == 404
        assert bad.json()["code"] == "TRACE_NOT_FOUND"

        ok = await client.post(
            "/feedback",
            json={"session_id": sid, "trace_id": trace_id, "helpful": True, "comment": "Muito claro"},
        )
        assert ok.status_code == 200
        assert ok.json() == {"recorded": True}
        assert len(tracer.trace_scores) == 1
        assert tracer.trace_scores[0]["name"] == "user_feedback"
        assert tracer.trace_scores[0]["value"] == 1.0


def test_eval_majority_cost_and_latency_summary():
    """T-12: summarize_results apura maioria N×, p50/p95 e custo USD com tabela datada."""
    results = [
        {"id": "c1", "passed": True, "seconds": 1.0, "input_tokens": 2000, "output_tokens": 500, "unverified": []},
        {"id": "c1", "passed": True, "seconds": 2.0, "input_tokens": 2000, "output_tokens": 500, "unverified": []},
        {"id": "c1", "passed": False, "seconds": 3.0, "input_tokens": 2000, "output_tokens": 500, "unverified": ["9999"]},
        {"id": "c2", "passed": False, "seconds": 4.0, "input_tokens": 1000, "output_tokens": 200, "unverified": []},
        {"id": "c2", "passed": False, "seconds": 5.0, "input_tokens": 1000, "output_tokens": 200, "unverified": []},
        {"id": "c2", "passed": True, "seconds": 6.0, "input_tokens": 1000, "output_tokens": 200, "unverified": []},
    ]
    summary = summarize_results(results, model="gemini-flash-lite-latest")
    assert summary["cases_total"] == 2
    assert summary["cases_majority_passed"] == 1
    assert summary["majority_rate"] == 0.5
    assert summary["runs_passed"] == 3
    assert summary["unverified_total"] == 1
    assert summary["latency_p50_s"] == 3.5
    assert summary["latency_p95_s"] == percentile([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], 95)
    assert summary["estimated_cost_usd"] == estimate_cost_usd("gemini-flash-lite-latest", 9000, 2100)
    assert estimate_cost_usd("ollama:llama3.1:8b", 10000, 2000) == 0.0
