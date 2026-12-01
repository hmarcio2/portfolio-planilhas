"""Testes de Ingestão Endereçada (DP-01), Catálogo Semântico (DP-02) e Expurgo LGPD (DP-03) — TF-03 (T-02, T-04, T-11)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from app.core.config import AppConfig
from app.infrastructure.db.catalog_repo import InMemoryCatalogRepository
from app.infrastructure.db.tenancy_repo import InMemoryTenancyRepository
from app.infrastructure.db.vector_repo import InMemoryVectorCatalogRepository
from app.main import create_app
from app.services.embeddings import DeterministicHashEmbedding
from app.services.parquet_storage import LocalFileStorage
from portfolio_core import Settings


def _setup_v2_app(tmp_path: Path):
    tenancy = InMemoryTenancyRepository()
    catalog = InMemoryCatalogRepository()
    vectors = InMemoryVectorCatalogRepository(catalog)
    storage = LocalFileStorage(tmp_path / "parquet")
    embeddings = DeterministicHashEmbedding(dimensions=768)
    cfg = AppConfig.from_env(
        settings=Settings(provider="echo"),
        env={"ADMIN_API_KEY": "adm_tf03", "STORAGE_ROOT": str(tmp_path / "parquet")},
    )
    app = create_app(
        config=cfg,
        storage=storage,
        embeddings=embeddings,
        tenancy_repo=tenancy,
        catalog_repo=catalog,
        vector_repo=vectors,
    )
    return app, storage, catalog, vectors


async def _provision_project(client: httpx.AsyncClient, tenant_slug: str, project_slug: str, scopes: list[str]) -> str:
    hdr = {"X-Admin-Key": "adm_tf03"}
    rt = await client.post("/api/v1/admin/tenants", json={"slug": tenant_slug, "name": tenant_slug.upper()}, headers=hdr)
    assert rt.status_code == 201
    rp = await client.post(
        f"/api/v1/admin/tenants/{rt.json()['id']}/projects",
        json={"slug": project_slug, "name": project_slug.title()},
        headers=hdr,
    )
    assert rp.status_code == 201
    rk = await client.post(
        f"/api/v1/admin/projects/{rp.json()['id']}/keys",
        json={"name": "key", "scopes": scopes},
        headers=hdr,
    )
    assert rk.status_code == 201
    return rk.json()["secret"]


@pytest.mark.asyncio
async def test_t02_versioned_parquet_ingestion_idempotency_and_cross_tenant_isolation(tmp_path: Path):
    """T-02 + T-03: DP-01 grava Parquets em tenants/{t}/projects/{p}/datasets/{d}/vN e bloqueia cross-tenant (404)."""
    app, storage, _, _ = _setup_v2_app(tmp_path)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        key_a = await _provision_project(client, "acme", "comercial", ["datasets:write", "datasets:read"])
        key_b = await _provision_project(client, "beta", "financas", ["datasets:write", "datasets:read"])

        csv_v1 = b"produto,receita,regiao\nNotebook,4500,Sul\nMouse,120,Norte\n"
        r1 = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key_a},
            data={"slug": "vendas", "description": "Faturamento mensal de vendas por regiao"},
            files={"file": ("vendas.csv", csv_v1, "text/csv")},
        )
        assert r1.status_code == 201
        d1 = r1.json()
        assert d1["urn"] == "urn:sheets:acme:comercial:vendas"
        assert d1["version"] == 1
        assert d1["storage_prefix"] == "tenants/acme/projects/comercial/datasets/vendas/v1"
        assert d1["idempotent"] is False
        assert await storage.exists("tenants/acme/projects/comercial/datasets/vendas/v1/vendas.parquet")

        # Reenvio idêntico -> idempotente (mantém v1)
        r1_dup = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key_a},
            data={"slug": "vendas", "description": "Faturamento mensal de vendas por regiao"},
            files={"file": ("vendas.csv", csv_v1, "text/csv")},
        )
        assert r1_dup.status_code == 201
        assert r1_dup.json()["version"] == 1
        assert r1_dup.json()["idempotent"] is True

        # Nova versão -> v2 gravado no novo prefixo
        csv_v2 = b"produto,receita,regiao\nNotebook,5000,Sul\nTeclado,250,Sudeste\n"
        r2 = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key_a},
            data={"slug": "vendas", "description": "Faturamento atualizado"},
            files={"file": ("vendas.csv", csv_v2, "text/csv")},
        )
        assert r2.status_code == 201
        assert r2.json()["version"] == 2
        assert await storage.exists("tenants/acme/projects/comercial/datasets/vendas/v2/vendas.parquet")

        # Schema do tenant A OK
        rs_ok = await client.get(f"/api/v1/datasets/{d1['dataset_id']}/schema", headers={"X-API-Key": key_a})
        assert rs_ok.status_code == 200
        assert rs_ok.json()["version"] == 2

        # Tenant B tentando ler dataset do Tenant A -> 404 DATASET_NOT_FOUND (sem vazar existência)
        rs_cross = await client.get(f"/api/v1/datasets/{d1['dataset_id']}/schema", headers={"X-API-Key": key_b})
        assert rs_cross.status_code == 404
        assert rs_cross.json()["code"] == "DATASET_NOT_FOUND"


@pytest.mark.asyncio
async def test_t04_semantic_catalog_search_is_project_scoped(tmp_path: Path):
    """T-04: DP-02 ranqueia dataset mais relevante e nunca vaza embeddings de outro projeto."""
    app, _, _, vectors = _setup_v2_app(tmp_path)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        key_a = await _provision_project(client, "acme", "ops", ["datasets:write", "datasets:read"])
        key_b = await _provision_project(client, "outro", "segredo", ["datasets:write", "datasets:read"])

        await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key_a},
            data={"slug": "vendas-receita", "description": "Planilha de vendas, faturamento e receita por produto"},
            files={"file": ("vendas.csv", b"produto,receita,faturamento\nA,100,100\n", "text/csv")},
        )
        await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key_a},
            data={"slug": "folha-rh", "description": "Folha salarial de funcionarios e departamentos de RH"},
            files={"file": ("rh.csv", b"funcionario,salario,departamento\nAna,5000,TI\n", "text/csv")},
        )
        # Dataset de outro tenant sobre vendas (nunca pode aparecer para key_a)
        await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key_b},
            data={"slug": "vendas-secretas", "description": "Faturamento vendas receita confidencial"},
            files={"file": ("secret.csv", b"receita,vendas\n99999,1\n", "text/csv")},
        )

        # Verifica que o summary_text indexado não contém valores de células (LGPD)
        for row in vectors.rows.values():
            assert "99999" not in row["summary_text"]
            assert "5000" not in row["summary_text"]

        res = await client.get("/api/v1/datasets?q=receita+de+vendas+e+faturamento", headers={"X-API-Key": key_a})
        assert res.status_code == 200
        body = res.json()
        assert body["mode"] == "semantic"
        assert len(body["items"]) == 2
        assert body["items"][0]["slug"] == "vendas-receita"
        assert all(item["urn"].startswith("urn:sheets:acme:ops:") for item in body["items"])


@pytest.mark.asyncio
async def test_t11_soft_delete_immediate_vector_wipe_and_physical_purge(tmp_path: Path):
    """T-11: soft-delete remove vetores na hora; ?purge=true e purge_expired apagam Parquets fisicamente."""
    app, storage, catalog, vectors = _setup_v2_app(tmp_path)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        key = await _provision_project(client, "acme", "lgpd", ["datasets:write", "datasets:read"])

        r_soft = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key},
            data={"slug": "clientes-a", "description": "Base de clientes A"},
            files={"file": ("a.csv", b"id,nome\n1,Joao\n", "text/csv")},
        )
        r_hard = await client.post(
            "/api/v1/datasets",
            headers={"X-API-Key": key},
            data={"slug": "clientes-b", "description": "Base de clientes B"},
            files={"file": ("b.csv", b"id,nome\n2,Maria\n", "text/csv")},
        )
        did_soft = r_soft.json()["dataset_id"]
        did_hard = r_hard.json()["dataset_id"]

        # 1) Delete com ?purge=true -> apaga Parquet e catálogo imediatamente
        del_hard = await client.delete(f"/api/v1/datasets/{did_hard}?purge=true", headers={"X-API-Key": key})
        assert del_hard.status_code == 200
        assert del_hard.json()["deleted"] is True
        assert del_hard.json()["purged"] is True
        assert del_hard.json()["files_removed"] == 1
        assert not await storage.exists("tenants/acme/projects/lgpd/datasets/clientes-b/v1/b.parquet")

        # 2) Soft-delete normal -> some do catálogo e da busca semântica imediatamente, mas Parquet aguarda job DP-03
        del_soft = await client.delete(f"/api/v1/datasets/{did_soft}", headers={"X-API-Key": key})
        assert del_soft.status_code == 200
        assert del_soft.json()["purged"] is False
        assert await storage.exists("tenants/acme/projects/lgpd/datasets/clientes-a/v1/a.parquet")
        assert len(vectors.rows) == 0

        # 3) Job DP-03 purge_expired remove fisicamente o Parquet do dataset soft-deleted
        stats = await app.state.container.ingestion_uc.purge_expired(
            now=datetime.now(timezone.utc) + timedelta(minutes=1)
        )
        assert stats["datasets_purged"] == 1
        assert stats["files_removed"] == 1
        assert not await storage.exists("tenants/acme/projects/lgpd/datasets/clientes-a/v1/a.parquet")
        assert len(catalog.datasets) == 0
