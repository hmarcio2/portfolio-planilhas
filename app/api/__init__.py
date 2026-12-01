"""Camada HTTP/SSE e injeção de dependências."""

from .a2a_routes import build_a2a_router
from .admin_routes import build_admin_router
from .auth import require_admin_key, require_project_auth
from .datasets_routes import build_datasets_router
from .dependencies import AppContainer, build_container
from .query_routes import build_query_router
from .routes import build_demo_router, build_router

__all__ = [
    "AppContainer",
    "build_a2a_router",
    "build_admin_router",
    "build_container",
    "build_datasets_router",
    "build_demo_router",
    "build_query_router",
    "build_router",
    "require_admin_key",
    "require_project_auth",
]
