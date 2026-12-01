"""Testes de Multi-Tenancy, IAM (API Keys SHA-256), Escopos, Revogação e Cotas (TF-02 · T-01, T-03, T-10)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from app.application.tenancy_uc import TenancyUseCase, hash_api_key
from app.core.config import AppConfig
from app.core.errors import ForbiddenScopeError, ProjectQuotaExceededError, UnauthorizedError
from app.domain import AuthScope
from app.infrastructure.db.tenancy_repo import InMemoryTenancyRepository
from app.main import create_app
from portfolio_core import Settings


def _make_app(tmp_path: Path, admin_key: str = "adm_secret_test_123"):
    repo = InMemoryTenancyRepository()
    cfg = AppConfig.from_env(
        settings=Settings(provider="echo"),
        env={"ADMIN_API_KEY": admin_key, "STORAGE_ROOT": str(tmp_path / "parquet")},
    )
    app = create_app(config=cfg, tenancy_repo=repo)
    return app, repo


@pytest.mark.asyncio
async def test_t01_admin_crud_api_key_hash_and_revocation(tmp_path: Path):
    """T-01: cria tenant, projeto e API Key (armazenada só como hash SHA-256); revogação bloqueia na hora."""
    app, repo = _make_app(tmp_path)
    admin_hdr = {"X-Admin-Key": "adm_secret_test_123"}
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Sem admin key -> 401
        r_no_auth = await client.post("/api/v1/admin/tenants", json={"slug": "acme", "name": "Acme"})
        assert r_no_auth.status_code == 401
        assert r_no_auth.json()["code"] == "UNAUTHORIZED"

        # Cria tenant
        r_t = await client.post("/api/v1/admin/tenants", json={"slug": "acme", "name": "Acme Corp"}, headers=admin_hdr)
        assert r_t.status_code == 201
        tid = r_t.json()["id"]

        # Duplicado -> 409
        r_dup = await client.post("/api/v1/admin/tenants", json={"slug": "acme", "name": "Outro"}, headers=admin_hdr)
        assert r_dup.status_code == 409
        assert r_dup.json()["code"] == "CONFLICT"

        # Cria projeto
        r_p = await client.post(
            f"/api/v1/admin/tenants/{tid}/projects",
            json={"slug": "comercial", "name": "Comercial", "daily_query_limit": 2, "retention_days": 15},
            headers=admin_hdr,
        )
        assert r_p.status_code == 201
        pid = r_p.json()["id"]

        # Emite API Key
        r_k = await client.post(
            f"/api/v1/admin/projects/{pid}/keys",
            json={"name": "erp-prod", "scopes": ["datasets:read", "agent:query"]},
            headers=admin_hdr,
        )
        assert r_k.status_code == 201
        key_body = r_k.json()
        secret = key_body["secret"]
        key_id = key_body["key_id"]
        assert secret.startswith("shk_live_")

        # Segredo em texto claro NUNCA está salvo no repositório (somente SHA-256)
        stored = next(iter(repo.api_keys.values()))
        assert stored["key_hash"] == hash_api_key(secret)
        assert secret not in str(stored)

        # Introspecção autenticada via X-API-Key e Authorization: Bearer
        r_me = await client.get("/api/v1/auth/me", headers={"X-API-Key": secret})
        assert r_me.status_code == 200
        assert r_me.json()["tenant_slug"] == "acme"
        assert r_me.json()["project_slug"] == "comercial"
        assert r_me.json()["scopes"] == ["agent:query", "datasets:read"]

        r_bearer = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {secret}"})
        assert r_bearer.status_code == 200

        # Revoga chave -> 401 imediato
        r_rev = await client.delete(f"/api/v1/admin/keys/{key_id}", headers=admin_hdr)
        assert r_rev.status_code == 200
        assert r_rev.json()["revoked"] is True

        r_after = await client.get("/api/v1/auth/me", headers={"X-API-Key": secret})
        assert r_after.status_code == 401
        assert r_after.json()["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_t03_scope_enforcement_and_cross_tenant_identity_isolation():
    """T-03: escopo insuficiente -> 403 FORBIDDEN_SCOPE; AuthContext sempre deriva da API Key."""
    repo = InMemoryTenancyRepository()
    uc = TenancyUseCase(repo)
    t_a = await uc.create_tenant(slug="tenant-a", name="A")
    p_a = await uc.create_project(tenant_id=t_a["id"], slug="proj-a", name="PA")
    k_read = await uc.issue_api_key(project_id=p_a["id"], name="readonly", scopes=["datasets:read"])

    ctx = await uc.authenticate(k_read["secret"], required_scope=AuthScope.DATASETS_READ)
    assert ctx.tenant_slug == "tenant-a"
    assert ctx.project_slug == "proj-a"

    with pytest.raises(ForbiddenScopeError) as exc_info:
        await uc.authenticate(k_read["secret"], required_scope=AuthScope.DATASETS_WRITE)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "FORBIDDEN_SCOPE"

    with pytest.raises(UnauthorizedError):
        await uc.authenticate("shk_live_invalida")


@pytest.mark.asyncio
async def test_t10_daily_project_quota_and_bootstrap_idempotency():
    """T-10: cota diária do projeto bloqueia com 429 PROJECT_QUOTA_EXCEEDED; bootstrap é idempotente."""
    repo = InMemoryTenancyRepository()
    uc = TenancyUseCase(repo)

    boot1 = await uc.bootstrap(tenant_slug="dev", project_slug="default", daily_query_limit=2)
    boot2 = await uc.bootstrap(tenant_slug="dev", project_slug="default", daily_query_limit=2)
    assert boot1["tenant"]["id"] == boot2["tenant"]["id"]
    assert boot1["project"]["id"] == boot2["project"]["id"]
    assert boot1["api_key"]["secret"] != boot2["api_key"]["secret"]

    ctx = await uc.authenticate(boot1["api_key"]["secret"], required_scope=AuthScope.AGENT_QUERY)
    assert await uc.assert_quota_available(ctx) == 0

    await uc.record_usage(project_id=ctx.project_id, channel="rest", input_tokens=100, output_tokens=50, cost_usd=Decimal("0.0001"))
    assert await uc.assert_quota_available(ctx) == 1

    await uc.record_usage(project_id=ctx.project_id, channel="a2a", input_tokens=200, output_tokens=80, cost_usd=Decimal("0.0002"))
    with pytest.raises(ProjectQuotaExceededError) as exc_info:
        await uc.assert_quota_available(ctx)
    assert exc_info.value.status_code == 429
    assert exc_info.value.code == "PROJECT_QUOTA_EXCEEDED"
