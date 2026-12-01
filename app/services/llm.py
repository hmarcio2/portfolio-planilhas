"""Fachada de integração com provedores de LLM e observabilidade via portfolio_core."""

from __future__ import annotations

from portfolio_core import LLMProvider, Settings, Tracer, get_provider, get_tracer


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Fábrica única do provedor de LLM a partir das configurações resolvidas."""
    return get_provider(settings)


def create_tracer() -> Tracer:
    """Fábrica única do tracer Langfuse (no-op seguro quando sem chaves)."""
    return get_tracer()
