"""CLI operacional da Plataforma Analista de Planilhas (`python -m app.cli ...`)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from app.application.tenancy_uc import TenancyUseCase
from app.core.config import AppConfig
from app.infrastructure.db import DatabaseManager
from app.infrastructure.db.tenancy_repo import SqlAlchemyTenancyRepository


async def _run_bootstrap(args: argparse.Namespace) -> int:
    cfg = AppConfig.from_env()
    if not cfg.database_url:
        print("ERRO: defina DATABASE_URL antes de executar o bootstrap.", file=sys.stderr)
        return 2
    db = DatabaseManager(cfg.database_url)
    try:
        uc = TenancyUseCase(SqlAlchemyTenancyRepository(db))
        result = await uc.bootstrap(
            tenant_slug=args.tenant,
            tenant_name=args.tenant_name,
            project_slug=args.project,
            project_name=args.project_name,
            key_name=args.key_name,
            daily_query_limit=args.daily_limit,
            retention_days=args.retention_days,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    finally:
        await db.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="CLI da Plataforma de Planilhas v2.0")
    sub = parser.add_subparsers(dest="command", required=True)

    p_boot = sub.add_parser("bootstrap", help="Cria tenant/projeto inicial e emite uma API Key de desenvolvimento")
    p_boot.add_argument("--tenant", default="dev", help="Slug do tenant (padrão: dev)")
    p_boot.add_argument("--tenant-name", default="Ambiente Local", help="Nome do tenant")
    p_boot.add_argument("--project", default="default", help="Slug do projeto (padrão: default)")
    p_boot.add_argument("--project-name", default="Projeto Padrão", help="Nome do projeto")
    p_boot.add_argument("--key-name", default="bootstrap-cli", help="Nome da API Key emitida")
    p_boot.add_argument("--daily-limit", type=int, default=500, help="Cota diária de consultas")
    p_boot.add_argument("--retention-days", type=int, default=30, help="Retenção padrão em dias")

    args = parser.parse_args(argv)
    if args.command == "bootstrap":
        return asyncio.run(_run_bootstrap(args))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
