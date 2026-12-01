"""Relatório em Markdown da análise (perguntas, respostas e SQL usado)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

from .models import Dataset


def build_report(dataset: Dataset) -> str:
    lines = [
        f"# Análise de {dataset.filename}",
        "",
        f"Gerado em {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC.",
        "",
        "## Tabelas",
        "",
        dataset.schema_text(),
        "",
    ]
    if not dataset.report:
        lines += ["_Nenhuma pergunta feita ainda._", ""]
    for i, item in enumerate(dataset.report, 1):
        lines += [f"## {i}. {item['question']}", "", item["answer"].strip(), ""]
        if item.get("unverified"):
            lines += [
                f"> **Atenção:** os números {', '.join(item['unverified'])} não aparecem nos resultados das "
                "consultas desta resposta. Confira-os antes de usar.",
                "",
            ]
        if item.get("charts"):
            lines += [f"_{item['charts']} gráfico(s) exibido(s) na interface._", ""]
        for sql in item.get("queries", []):
            lines += ["```sql", sql.strip(), "```", ""]
    lines += ["---", "Respostas geradas por IA a partir de consultas SQL sobre a planilha; confira os números críticos."]
    return "\n".join(lines) + "\n"


def build_conversation_report(title: str, entries: Sequence[dict[str, Any]]) -> str:
    """Gera relatório Markdown auditável a partir das entradas persistidas em `conversations`."""
    lines = [
        f"# Análise — {title}",
        "",
        f"Gerado em {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC.",
        "",
    ]
    if not entries:
        lines += ["_Nenhuma pergunta registrada nesta conversa._", ""]
    for i, item in enumerate(entries, 1):
        lines += [f"## {i}. {item.get('question', '')}", ""]
        datasets_used = item.get("datasets_used") or []
        if datasets_used:
            lines += [f"_Datasets consultados:_ {', '.join(f'`{u}`' for u in datasets_used)}", ""]
        lines += [str(item.get("answer", "")).strip(), ""]
        if item.get("unverified"):
            lines += [
                f"> **Atenção:** os números {', '.join(item['unverified'])} não aparecem nos resultados das "
                "consultas desta resposta. Confira-os antes de usar.",
                "",
            ]
        if item.get("charts"):
            lines += [f"_{len(item['charts']) if isinstance(item['charts'], list) else item['charts']} gráfico(s) gerado(s)._", ""]
        for sql in item.get("queries", []):
            lines += ["```sql", str(sql).strip(), "```", ""]
    lines += ["---", "Respostas geradas por IA a partir de consultas SQL sobre os datasets autorizados; confira os números críticos."]
    return "\n".join(lines) + "\n"
