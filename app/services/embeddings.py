"""Adaptadores de EmbeddingPort (DP-02): projeção determinística local e Gemini Embeddings API."""

from __future__ import annotations

import hashlib
import math
import os
import re
import unicodedata

import httpx

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


def _normalize_text(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(c for c in norm if not unicodedata.combining(c)).lower()
    return ascii_text


class DeterministicHashEmbedding:
    """Embedding determinístico de 768 dims baseado em tokens + trigramas (offline, custo zero, sem downloads)."""

    def __init__(self, *, dimensions: int = 768, model_name: str = "local-hash-v1") -> None:
        self._dimensions = dimensions
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def embed_sync(self, text: str) -> list[float]:
        vec = [0.0] * self._dimensions
        norm = _normalize_text(text)
        tokens = _TOKEN_RE.findall(norm)
        features: list[tuple[str, float]] = []
        for tok in tokens:
            features.append((f"w:{tok}", 2.0))
            if len(tok) >= 4:
                for i in range(len(tok) - 2):
                    features.append((f"g:{tok[i:i+3]}", 0.5))
        if not features:
            features.append(("empty", 1.0))

        for feat, weight in features:
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            idx1 = int.from_bytes(digest[0:4], "big") % self._dimensions
            sign1 = 1.0 if (digest[4] & 1) == 0 else -1.0
            idx2 = int.from_bytes(digest[5:9], "big") % self._dimensions
            sign2 = 1.0 if (digest[9] & 1) == 0 else -1.0
            vec[idx1] += sign1 * weight
            vec[idx2] += sign2 * (weight * 0.5)

        magnitude = math.sqrt(sum(v * v for v in vec))
        if magnitude > 0:
            vec = [v / magnitude for v in vec]
        return vec

    async def embed_text(self, text: str) -> list[float]:
        return self.embed_sync(text)


class GeminiEmbeddingAdapter:
    """Adaptador assíncrono para Google Gemini Embeddings API (`text-embedding-004`)."""

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "text-embedding-004",
        dimensions: int = 768,
        timeout_s: float = 10.0,
    ) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._dimensions = dimensions
        self._timeout_s = timeout_s
        self._fallback = DeterministicHashEmbedding(dimensions=dimensions, model_name="local-hash-v1")

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed_text(self, text: str) -> list[float]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self._model_name}:embedContent"
        payload = {
            "model": f"models/{self._model_name}",
            "content": {"parts": [{"text": text[:6000]}]},
            "outputDimensionality": self._dimensions,
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout_s) as client:
                resp = await client.post(url, params={"key": self._api_key}, json=payload)
                resp.raise_for_status()
                values = resp.json()["embedding"]["values"]
                if len(values) == self._dimensions:
                    return [float(v) for v in values]
        except Exception:
            # Fallback resiliente mantém DP-02 funcional caso a API de embedding esteja fora
            return await self._fallback.embed_text(text)
        return await self._fallback.embed_text(text)


def create_embedding_adapter(
    *,
    model_name: str = "text-embedding-004",
    dimensions: int = 768,
    prefer_local: bool | None = None,
) -> DeterministicHashEmbedding | GeminiEmbeddingAdapter:
    mode = (os.environ.get("PORTFOLIO_SHEETS_EMBEDDING_PROVIDER") or "").strip().lower()
    api_key = (os.environ.get("GOOGLE_API_KEY") or "").strip()
    use_local = prefer_local is True or mode == "local" or not api_key
    if use_local:
        return DeterministicHashEmbedding(dimensions=dimensions)
    return GeminiEmbeddingAdapter(api_key=api_key, model_name=model_name, dimensions=dimensions)
