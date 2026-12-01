"""Avalia o agente de planilhas contra perguntas com gabarito (padrão Eval N× · ADR-004).

Uso (na pasta 02-agente-planilhas, com GOOGLE_API_KEY, ou a chave do provedor escolhido, definida):

    ../.venv/Scripts/python -m evaluation.run_eval                      # Gemini Flash-Lite (padrão)
    ../.venv/Scripts/python -m evaluation.run_eval --only receita_total regiao_top
    ../.venv/Scripts/python -m evaluation.run_eval --provider ollama --model llama3.1:8b
    ../.venv/Scripts/python -m evaluation.run_eval --provider anthropic --model claude-sonnet-5-5 --runs 3

Gasta tokens de verdade: cada pergunta usa vários passos do agente. Comece com --only e --runs 1.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import json
import math
import sys
import tempfile
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from app.agents.sheets_analyst import run_agent
from app.domain.models import Limits
from app.domain.ports import DatasetMount
from app.domain.urn import DatasetURN
from app.services.duckdb_engine import DuckDBSandboxEngine
from app.services.parquet_storage import LocalFileStorage, convert_spreadsheet_to_parquets
from app.services.storage import DatasetStore
from portfolio_core import LLMError, Settings, get_provider

from .cases import (
    Case,
    build_cases,
    build_multi_dataset_cases,
    build_product_catalog,
    build_sales,
    to_xlsx_bytes,
)

RESULTS_DIR = Path(__file__).resolve().parent / "results"

# Tabela de preços datada (US$ por 1 milhão de tokens: entrada, saída).
# Valores de referência estimados; atualizar quando o provedor alterar a tabela.
PRICING_UPDATED = "2026-11-30"
PRICING_TABLE_PER_M: dict[str, tuple[float, float]] = {
    "gemini-flash-lite-latest": (0.10, 0.40),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-flash": (0.30, 2.50),
    "claude-sonnet-5-5": (3.00, 15.00),
    "claude-haiku-4-5": (1.00, 5.00),
    "gpt-4o-mini": (0.15, 0.60),
    "echo": (0.0, 0.0),
}


def estimate_cost_usd(model: str | None, input_tokens: int, output_tokens: int) -> float | None:
    """Estima custo em USD usando a tabela datada; retorna None para modelos desconhecidos."""
    key = (model or "").strip().lower()
    if not key:
        return None
    if key.startswith("ollama:") or key in {"ollama", "echo"}:
        return 0.0
    rate = PRICING_TABLE_PER_M.get(key)
    if rate is None:
        for known, known_rate in PRICING_TABLE_PER_M.items():
            if known in key:
                rate = known_rate
                break
    if rate is None:
        return None
    in_per_m, out_per_m = rate
    return round((input_tokens / 1_000_000) * in_per_m + (output_tokens / 1_000_000) * out_per_m, 6)


def percentile(values: list[float], p: float) -> float:
    """Percentil linear simples (0..100) sem dependências externas."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 3)
    pos = (len(ordered) - 1) * (p / 100.0)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return round(ordered[lo], 3)
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo), 3)


def summarize_results(results: list[dict], *, model: str | None = None) -> dict:
    """Agrega resultados por maioria N×, latência p50/p95, ancoragem e custo estimado."""
    by_case: dict[str, list[dict]] = defaultdict(list)
    for item in results:
        by_case[item["id"]].append(item)

    per_case = []
    majority_passed_cases = 0
    for case_id, runs in by_case.items():
        ok_count = sum(1 for r in runs if r["passed"])
        majority = ok_count > (len(runs) / 2)
        if majority:
            majority_passed_cases += 1
        in_tok = sum(int(r.get("input_tokens", 0)) for r in runs)
        out_tok = sum(int(r.get("output_tokens", 0)) for r in runs)
        per_case.append(
            {
                "id": case_id,
                "runs": len(runs),
                "passed_runs": ok_count,
                "majority_passed": majority,
                "unverified_runs": sum(1 for r in runs if r.get("unverified")),
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "estimated_cost_usd": estimate_cost_usd(model, in_tok, out_tok),
            }
        )

    total_in = sum(int(r.get("input_tokens", 0)) for r in results)
    total_out = sum(int(r.get("output_tokens", 0)) for r in results)
    latencies = [float(r.get("seconds", 0.0)) for r in results]
    total_passed_runs = sum(1 for r in results if r["passed"])
    return {
        "pricing_updated": PRICING_UPDATED,
        "cases_total": len(per_case),
        "cases_majority_passed": majority_passed_cases,
        "majority_rate": round(majority_passed_cases / len(per_case), 4) if per_case else 0.0,
        "runs_total": len(results),
        "runs_passed": total_passed_runs,
        "unverified_total": sum(len(r.get("unverified") or []) for r in results),
        "latency_p50_s": percentile(latencies, 50),
        "latency_p95_s": percentile(latencies, 95),
        "input_tokens": total_in,
        "output_tokens": total_out,
        "estimated_cost_usd": estimate_cost_usd(model, total_in, total_out),
        "per_case": per_case,
    }


async def run_case(provider, store: DatasetStore, xlsx: bytes, case: Case) -> dict:
    dataset = store.create("vendas.xlsx", xlsx)  # sessão nova por pergunta: sem contaminação entre casos
    started = time.monotonic()
    answer, error, queries, charts, usage, unverified = "", None, [], 0, None, []
    try:
        async for ev in run_agent(provider, dataset, [{"role": "user", "content": case.question}]):
            if ev.kind == "done":
                answer, queries, charts, usage = (
                    ev.data["answer"],
                    ev.data["queries"],
                    ev.data["charts"],
                    ev.data["usage"],
                )
                unverified = ev.data["unverified"]
            elif ev.kind == "error":
                error = ev.data["error"]
    except LLMError as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        store.delete(dataset.session_id)
    passed = error is None and bool(answer) and case.check(answer) and not unverified  # número inventado reprova
    return {
        "id": case.id,
        "question": case.question,
        "expected": case.expected,
        "note": case.note,
        "passed": passed,
        "unverified": unverified,
        "error": error,
        "answer": answer,
        "queries": queries,
        "charts": charts,
        "seconds": round(time.monotonic() - started, 1),
        "input_tokens": usage.input_tokens if usage else 0,
        "output_tokens": usage.output_tokens if usage else 0,
    }


async def run_multi_dataset_case(
    provider,
    engine: DuckDBSandboxEngine,
    mounts: list[DatasetMount],
    case: Case,
) -> dict:
    started = time.monotonic()
    answer, error, queries, charts, usage, unverified = "", None, [], 0, None, []
    try:
        async with engine.mount_session(mounts) as dataset:
            async for ev in run_agent(provider, dataset, [{"role": "user", "content": case.question}]):
                if ev.kind == "done":
                    answer, queries, charts, usage = (
                        ev.data["answer"],
                        ev.data["queries"],
                        ev.data["charts"],
                        ev.data["usage"],
                    )
                    unverified = ev.data["unverified"]
                elif ev.kind == "error":
                    error = ev.data["error"]
    except LLMError as exc:
        error = f"{type(exc).__name__}: {exc}"
    passed = error is None and bool(answer) and case.check(answer) and not unverified
    return {
        "id": case.id,
        "question": case.question,
        "expected": case.expected,
        "note": case.note,
        "passed": passed,
        "unverified": unverified,
        "error": error,
        "answer": answer,
        "queries": queries,
        "charts": charts,
        "seconds": round(time.monotonic() - started, 1),
        "input_tokens": usage.input_tokens if usage else 0,
        "output_tokens": usage.output_tokens if usage else 0,
    }


async def main_async(args) -> int:
    base = Settings.from_env()
    settings = dataclasses.replace(
        base,
        provider="echo" if args.offline else (args.provider or base.provider),
        model=args.model or base.model,
        effort=args.effort,
        max_tokens=4000,
    ).resolved()
    if settings.provider == "echo" and not args.offline:
        print(
            "Nenhum provedor configurado. Defina GOOGLE_API_KEY (padrão: gemini-flash-lite-latest) ou "
            "ANTHROPIC_API_KEY, ou LLM_PROVIDER/LLM_MODEL, e rode de novo "
            "(ou use --offline para só testar o runner).",
            file=sys.stderr,
        )
        return 2
    provider = get_provider(settings)

    df = build_sales()
    df_cat = build_product_catalog()
    xlsx = to_xlsx_bytes(df)
    xlsx_cat = to_xlsx_bytes(df_cat, sheet="Catalogo")
    single_cases = [c for c in build_cases(df) if not args.only or c.id in args.only]
    multi_cases = (
        [c for c in build_multi_dataset_cases(df, df_cat) if not args.only or c.id in args.only]
        if getattr(args, "include_multi", True)
        else []
    )
    total_cases = len(single_cases) + len(multi_cases)
    if total_cases == 0:
        print("Nenhum caso corresponde a --only.", file=sys.stderr)
        return 2

    print(
        f"Provedor: {settings.provider} · modelo: {settings.model or '-'} · {total_cases} casos "
        f"({len(single_cases)} single + {len(multi_cases)} multi-dataset JOIN) × {args.runs} execução(ões)"
        f"{' · OFFLINE' if args.offline else ''}\n",
        flush=True,
    )
    delay_s = max(0.0, float(getattr(args, "delay", 0.0)))
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        store = DatasetStore(Limits(max_sessions=2), root=tmp_path)
        for case in single_cases:
            for run in range(args.runs):
                r = await run_case(provider, store, xlsx, case)
                r["run"] = run + 1
                results.append(r)
                mark = "OK  " if r["passed"] else "FALHA"
                print(
                    f"[{mark}] {r['id']:<14} {r['seconds']:>5}s  {len(r['queries'])} SQL  "
                    f"{r['input_tokens']}→{r['output_tokens']} tok  esperado: {r['expected']}",
                    flush=True,
                )
                if not r["passed"]:
                    print(f"         resposta: {(r['error'] or r['answer'])[:300]!r}", flush=True)
                    if r["unverified"]:
                        print(f"         números que nenhuma consulta produziu: {r['unverified']}", flush=True)
                if delay_s > 0:
                    await asyncio.sleep(delay_s)
        store.close_all()

        if multi_cases:
            from uuid import uuid4

            storage = LocalFileStorage(tmp_path / "pq")
            limits = Limits(max_bytes=25 * 1024 * 1024)
            pq_sales, tbl_sales = convert_spreadsheet_to_parquets("vendas.xlsx", xlsx, limits)
            pq_cat, tbl_cat = convert_spreadsheet_to_parquets("catalogo.xlsx", xlsx_cat, limits)
            urn_sales = DatasetURN("eval", "suite", "vendas")
            urn_cat = DatasetURN("eval", "suite", "catalogo")
            for tname, raw in pq_sales.items():
                await storage.put_bytes(f"{urn_sales.storage_prefix(1)}/{tname}.parquet", raw)
            for tname, raw in pq_cat.items():
                await storage.put_bytes(f"{urn_cat.storage_prefix(1)}/{tname}.parquet", raw)
            mounts = [
                DatasetMount(uuid4(), urn_sales, 1, urn_sales.storage_prefix(1), tuple(tbl_sales)),
                DatasetMount(uuid4(), urn_cat, 1, urn_cat.storage_prefix(1), tuple(tbl_cat)),
            ]
            engine = DuckDBSandboxEngine(storage, max_concurrent=2)
            for case in multi_cases:
                for run in range(args.runs):
                    r = await run_multi_dataset_case(provider, engine, mounts, case)
                    r["run"] = run + 1
                    results.append(r)
                    mark = "OK  " if r["passed"] else "FALHA"
                    print(
                        f"[{mark}] {r['id']:<14} {r['seconds']:>5}s  {len(r['queries'])} SQL  "
                        f"{r['input_tokens']}→{r['output_tokens']} tok  esperado: {r['expected']}",
                        flush=True,
                    )
                    if not r["passed"]:
                        print(f"         resposta: {(r['error'] or r['answer'])[:300]!r}", flush=True)
                        if r["unverified"]:
                            print(f"         números que nenhuma consulta produziu: {r['unverified']}", flush=True)
                    if delay_s > 0:
                        await asyncio.sleep(delay_s)

    model_label = "echo" if args.offline else (settings.model or settings.provider)
    summary = summarize_results(results, model=model_label)
    print(
        f"\nAcertos (execuções): {summary['runs_passed']}/{summary['runs_total']} · "
        f"Maioria por caso: {summary['cases_majority_passed']}/{summary['cases_total']} "
        f"({summary['majority_rate'] * 100:.1f}%)"
    )
    cost_str = f"US$ {summary['estimated_cost_usd']:.5f}" if summary["estimated_cost_usd"] is not None else "n/d"
    print(
        f"Latência: p50={summary['latency_p50_s']}s · p95={summary['latency_p95_s']}s · "
        f"Tokens: {summary['input_tokens']} entrada · {summary['output_tokens']} saída · "
        f"Custo estimado ({PRICING_UPDATED}): {cost_str}"
    )
    manual = [r["id"] for r in results if r["note"] == "Revisão manual recomendada"]
    if manual:
        print(f"Revise a mão: {', '.join(dict.fromkeys(manual))} (a checagem automática é aproximada).")

    RESULTS_DIR.mkdir(exist_ok=True)
    tag = f"{settings.provider}-{settings.model or 'default'}".replace("/", "_").replace(":", "_")
    out = RESULTS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{tag}{'-offline' if args.offline else ''}.json"
    out.write_text(
        json.dumps(
            {
                "provider": settings.provider,
                "model": settings.model,
                "effort": settings.effort,
                "runs": args.runs,
                "summary": summary,
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Detalhes: {out}")
    return 0 if summary["cases_majority_passed"] == summary["cases_total"] else 1


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # consoles Windows (cp1252) não têm todos os caracteres
        stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--provider", help="google_genai | anthropic | openai | ollama (padrão: LLM_PROVIDER / automático)")
    p.add_argument("--model", help="padrão: LLM_MODEL ou o modelo mínimo do provedor (gemini-flash-lite-latest)")
    p.add_argument(
        "--effort",
        default="medium",
        choices=["low", "medium", "high", "xhigh", "max"],
        help="só vale para Anthropic",
    )
    p.add_argument("--runs", type=int, default=1, help="repetições por pergunta (mede a variação)")
    p.add_argument("--delay", type=float, default=0.0, help="pausa em segundos entre execuções (útil p/ Free Tier RPM)")
    p.add_argument("--only", nargs="*", help="ids de casos a rodar")
    p.add_argument("--offline", action="store_true", help="usa o provedor echo, sem API (só testa o runner)")
    sys.exit(asyncio.run(main_async(p.parse_args())))


if __name__ == "__main__":
    main()
