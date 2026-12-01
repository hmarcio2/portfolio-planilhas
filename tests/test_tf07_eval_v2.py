"""Testes da suíte ampliada de avaliação v2.0 (EV-01..EV-14 · TF-07)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.application.ingestion_uc import IngestionUseCase
from app.domain import Limits
from app.infrastructure.db.catalog_repo import InMemoryCatalogRepository
from app.infrastructure.db.tenancy_repo import InMemoryTenancyRepository
from app.infrastructure.db.vector_repo import InMemoryVectorCatalogRepository
from app.application.tenancy_uc import TenancyUseCase
from app.services.embeddings import DeterministicHashEmbedding
from app.services.parquet_storage import LocalFileStorage, convert_spreadsheet_to_parquets
from evaluation.cases import (
    build_cases,
    build_multi_dataset_cases,
    build_product_catalog,
    build_sales,
)


def test_ev01_to_ev13_deterministic_cases_and_multi_dataset_oracle():
    df_sales = build_sales(seed=7, rows=600)
    df_cat = build_product_catalog()
    single = build_cases(df_sales)
    multi = build_multi_dataset_cases(df_sales, df_cat)

    assert len(single) == 10
    assert len(multi) == 3
    assert {c.id for c in multi} == {"join_cat_top", "join_margem", "join_sul_beb"}
    # Verifica que o oráculo aceita o próprio valor esperado formatado
    for c in multi:
        assert c.check(f"O resultado calculado foi {c.expected}.")


@pytest.mark.asyncio
async def test_ev14_semantic_discovery_ranks_sales_and_catalog_above_hr(tmp_path: Path):
    """EV-14: descoberta semântica pgvector seleciona `vendas` e `catalogo` antes de `folha-rh`."""
    tenancy = TenancyUseCase(InMemoryTenancyRepository())
    boot = await tenancy.bootstrap(tenant_slug="eval", project_slug="suite")
    ctx = await tenancy.authenticate(boot["api_key"]["secret"])

    catalog = InMemoryCatalogRepository()
    vectors = InMemoryVectorCatalogRepository(catalog)
    ingestion = IngestionUseCase(
        catalog=catalog,
        vectors=vectors,
        storage=LocalFileStorage(tmp_path / "pq"),
        embeddings=DeterministicHashEmbedding(dimensions=768),
        converter=convert_spreadsheet_to_parquets,
        auth_limits=Limits(max_bytes=25 * 1024 * 1024),
    )

    await ingestion.ingest_dataset(
        ctx,
        filename="vendas.csv",
        data=b"regiao,produto,quantidade,preco_unitario\nSul,Cafe,10,20\n",
        slug="vendas",
        description="Vendas de produtos por regiao com quantidade e preco unitario",
    )
    await ingestion.ingest_dataset(
        ctx,
        filename="catalogo.csv",
        data=b"produto,categoria,custo_unitario\nCafe,Bebidas,8.5\n",
        slug="catalogo",
        description="Catalogo de produtos com categoria e custo unitario para calculo de margem",
    )
    await ingestion.ingest_dataset(
        ctx,
        filename="rh.csv",
        data=b"colaborador,cargo,ferias_dias\nLucas,Analista,30\n",
        slug="folha-rh",
        description="Escala de ferias e cargos de colaboradores de recursos humanos",
    )

    mounts = await ingestion.resolve_mounts(
        ctx,
        question="Qual a margem bruta e custo unitario por categoria de produto nas vendas?",
        max_datasets=2,
    )
    slugs = {m.urn.dataset_slug for m in mounts}
    assert slugs == {"vendas", "catalogo"}
