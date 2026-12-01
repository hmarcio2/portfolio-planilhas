"""Testes de fronteiras arquiteturais via AST (T-14 · ADR-000, ADR-011, RNF-05)."""

from __future__ import annotations

import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent / "app"


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                prefix = "." * node.level
                found.add(prefix + node.module)
    return found


def test_domain_layer_does_not_depend_on_web_db_or_outer_layers():
    """app/domain/ deve permanecer puro: sem FastAPI, Starlette, SQLAlchemy, asyncpg ou camadas externas."""
    forbidden_prefixes = (
        "fastapi",
        "starlette",
        "httpx",
        "sqlalchemy",
        "asyncpg",
        "alembic",
        "pgvector",
        "portfolio_core",
        "app.api",
        "app.services",
        "app.agents",
        "app.core",
        "app.infrastructure",
        "app.application",
    )
    for py_file in (APP_ROOT / "domain").rglob("*.py"):
        imports = _imported_modules(py_file)
        violations = [m for m in imports if m.startswith(forbidden_prefixes)]
        assert not violations, f"{py_file.name} violou fronteira do domínio: {violations}"


def test_domain_ports_and_urn_have_zero_third_party_dependencies():
    """domain/ports.py e domain/urn.py só podem depender da biblioteca padrão e do próprio domínio."""
    for name in ("ports.py", "urn.py"):
        imports = _imported_modules(APP_ROOT / "domain" / name)
        violations = [m for m in imports if m.startswith(("duckdb", "pandas", "openpyxl"))]
        assert not violations, f"{name} importou dependência de terceiros: {violations}"


def test_agent_internals_are_private_to_sheets_analyst():
    """Nenhum código fora de app/agents/sheets_analyst/ pode importar submódulos privados (_*.py)."""
    agent_dir = (APP_ROOT / "agents" / "sheets_analyst").resolve()
    for py_file in APP_ROOT.rglob("*.py"):
        if agent_dir in py_file.resolve().parents:
            continue
        imports = _imported_modules(py_file)
        violations = [m for m in imports if "sheets_analyst._" in m]
        assert not violations, f"{py_file} importou interno privado do agente: {violations}"


def test_services_and_db_infrastructure_do_not_depend_on_api_routes():
    """app/services/ e app/infrastructure/db/ não podem importar app/api/ nem FastAPI."""
    for subdir in ("services", "infrastructure/db"):
        target = APP_ROOT / subdir
        if not target.exists():
            continue
        for py_file in target.rglob("*.py"):
            imports = _imported_modules(py_file)
            violations = [m for m in imports if m.startswith(("fastapi", "starlette", "app.api"))]
            assert not violations, f"{py_file} importou camada HTTP/API: {violations}"


def test_application_layer_does_not_depend_on_http_or_orm():
    """Quando existir, app/application/ depende apenas de domain/ e portas — nunca de FastAPI ou SQLAlchemy."""
    app_layer = APP_ROOT / "application"
    if not app_layer.exists():
        return
    for py_file in app_layer.rglob("*.py"):
        imports = _imported_modules(py_file)
        violations = [
            m for m in imports if m.startswith(("fastapi", "starlette", "sqlalchemy", "asyncpg", "app.api"))
        ]
        assert not violations, f"{py_file} violou fronteira da camada application/: {violations}"
