"""Atualiza assets/index-data.js da Documentação modular a partir de manifest.json e pages/**/*.html.

Sem dependências externas (somente biblioteca padrão do Python).
Funciona tanto em file:// quanto em http:// (GitHub Pages / VPS).
"""
from __future__ import annotations

import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ID_PREFIX_RE = re.compile(r"^(CAP|API|AGT|QAS|ADR|UC|DP|ML|EV|RB|A|S)-(\d+)$")


def _strip_tags(fragment: str) -> str:
    txt = re.sub(r"<script\b[^>]*>.*?</script>", " ", fragment, flags=re.S | re.I)
    txt = re.sub(r"<style\b[^>]*>.*?</style>", " ", txt, flags=re.S | re.I)
    txt = re.sub(r"<svg\b[^>]*>.*?</svg>", " ", txt, flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", html.unescape(txt)).strip()


class _DocPageAnalyzer(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.todos = 0
        self.first_td_texts: list[str] = []
        self.adrs: list[dict] = []
        self._in_article = False
        self._article_depth = 0
        self._in_tr = False
        self._in_td = False
        self._cur_cell: list[str] = []
        self._cell_idx = 0
        self._in_adr = False
        self._adr_depth = 0
        self._in_adr_h3 = False
        self._cur_adr: dict | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        cls = (a.get("class") or "").split()

        if tag == "article" and "sub" in cls and not self._in_article:
            self._in_article = True
            self._article_depth = 1
        elif self._in_article and tag == "article":
            self._article_depth += 1

        if self._in_article and "todo" in cls and "data-demo" not in a:
            self.todos += 1

        if tag == "article" and "adr" in cls:
            self._in_adr = True
            self._adr_depth = 1
            self._cur_adr = {"id": a.get("id") or "", "status": a.get("data-status") or "", "has_todo_h3": False}
            self.adrs.append(self._cur_adr)
        elif self._in_adr:
            if tag == "article":
                self._adr_depth += 1
            if tag == "h3":
                self._in_adr_h3 = True
            if self._in_adr_h3 and "todo" in cls and self._cur_adr is not None:
                self._cur_adr["has_todo_h3"] = True

        if self._in_article:
            if tag == "tr":
                self._in_tr = True
                self._cell_idx = 0
            elif tag == "td" and self._in_tr:
                self._in_td = True
                self._cur_cell = []
            elif tag == "th" and self._in_tr:
                self._cell_idx += 1

    def handle_data(self, data: str) -> None:
        if self._in_td:
            self._cur_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._in_adr:
            if tag == "h3":
                self._in_adr_h3 = False
            if tag == "article":
                self._adr_depth -= 1
                if self._adr_depth == 0:
                    self._in_adr = False
                    self._cur_adr = None

        if self._in_article:
            if tag == "td" and self._in_td:
                txt = re.sub(r"\s+", " ", "".join(self._cur_cell)).strip()
                if self._cell_idx == 0:
                    self.first_td_texts.append(txt)
                self._cell_idx += 1
                self._in_td = False
            elif tag == "tr" and self._in_tr:
                self._in_tr = False
            if tag == "article":
                self._article_depth -= 1
                if self._article_depth == 0:
                    self._in_article = False


def construir_indice(raiz: Path) -> dict:
    manifest = json.loads((raiz / "manifest.json").read_text(encoding="utf-8"))
    inventory_sets: dict[str, set[str]] = {}
    decisions = {"aceita": 0, "proposta": 0, "substituida": 0, "rejeitada": 0}
    search_items: list[dict] = []
    sections_out: list[dict] = []
    done_sections = 0
    total_todos = 0

    for s_idx, sec in enumerate(manifest.get("sections", []), 1):
        sec_status = sec.get("status") or "vazio"
        if sec_status == "decidido":
            done_sections += 1
        sec_todos = 0
        pages_out = []

        for p_idx, pg in enumerate(sec.get("pages", []), 1):
            rel_file = pg["file"]
            fpath = raiz / rel_file
            raw = fpath.read_text(encoding="utf-8") if fpath.exists() else ""
            num = f"{s_idx}.{p_idx}"

            pa = _DocPageAnalyzer()
            pa.feed(raw)
            sec_todos += pa.todos
            total_todos += pa.todos

            for cell in pa.first_td_texts:
                m = ID_PREFIX_RE.match(cell)
                if m:
                    inventory_sets.setdefault(m.group(1), set()).add(cell)

            for adr in pa.adrs:
                if not adr["has_todo_h3"] and adr["status"] in decisions:
                    decisions[adr["status"]] += 1
                    inventory_sets.setdefault("ADR", set()).add(adr["id"] or f"ADR-{decisions[adr['status']]}")

            art_m = re.search(r'<article\s+class="sub[^"]*"[^>]*>(.*)</article>', raw, re.S)
            plain = _strip_tags(art_m.group(1) if art_m else raw)
            search_items.append({
                "id": pg["id"],
                "num": num,
                "title": pg["title"],
                "file": rel_file,
                "text": plain,
            })
            pages_out.append({
                "id": pg["id"],
                "num": num,
                "title": pg["title"],
                "file": rel_file,
                "todos": pa.todos,
            })

        sections_out.append({
            "id": sec["id"],
            "num": s_idx,
            "title": sec["title"],
            "desc": sec.get("desc", ""),
            "status": sec_status,
            "ask": sec.get("ask", ""),
            "make": sec.get("make", ""),
            "done": sec.get("done", ""),
            "todos": sec_todos,
            "pages": pages_out,
        })

    return {
        "meta": manifest.get("meta", {}),
        "audience_views": manifest.get("audience_views", []),
        "sections": sections_out,
        "stats": {
            "doneSections": done_sections,
            "totalSections": len(sections_out),
            "totalTodos": total_todos,
        },
        "inventory": {k: len(v) for k, v in sorted(inventory_sets.items())},
        "decisions": decisions,
        "search": search_items,
    }


def render_index_js(dados: dict) -> str:
    payload = json.dumps(dados, ensure_ascii=False, indent=2)
    return (
        "/* Gerado automaticamente por scripts/atualizar_indice.py — não edite à mão. */\n"
        f"window.PLAN_DATA = {payload};\n"
    )


def atualizar(raiz: Path) -> Path:
    dados = construir_indice(raiz)
    destino = raiz / "assets" / "index-data.js"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(render_index_js(dados), encoding="utf-8", newline="\n")
    return destino


def main() -> int:
    raiz = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    if not (raiz / "manifest.json").exists():
        print("ERRO: manifest.json não encontrado em", raiz)
        return 1
    out = atualizar(raiz)
    print("Índice atualizado em", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
