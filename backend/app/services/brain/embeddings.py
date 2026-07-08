"""Pluggable text embeddings — Gemini (prod) or local cosine fallback (dev)."""

from __future__ import annotations

import hashlib
import logging
import math
from typing import Protocol

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

EMBED_DIM = 384


class EmbeddingProvider(Protocol):
    async def embed(self, text: str) -> list[float]: ...


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def _local_embed(text: str, dim: int = EMBED_DIM) -> list[float]:
    """Deterministic bag-of-words hash embedding for local dev (no API key)."""
    vec = [0.0] * dim
    tokens = [t for t in text.lower().split() if len(t) > 2]
    if not tokens:
        return vec
    for tok in tokens:
        h = int(hashlib.sha256(tok.encode()).hexdigest(), 16)
        for i in range(8):
            idx = (h + i * 9973) % dim
            vec[idx] += 1.0
    return _normalize(vec)


class GeminiEmbeddingProvider:
    async def embed(self, text: str) -> list[float]:
        if not settings.gemini_api_key:
            return _local_embed(text)
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "text-embedding-004:embedContent"
        )
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                url,
                params={"key": settings.gemini_api_key},
                json={"content": {"parts": [{"text": text[:8000]}]}},
            )
            if res.status_code >= 400:
                logger.warning("Gemini embed failed (%s), using local fallback", res.status_code)
                return _local_embed(text)
            data = res.json()
            values = data.get("embedding", {}).get("values") or []
            return _normalize([float(v) for v in values]) if values else _local_embed(text)


class LocalEmbeddingProvider:
    async def embed(self, text: str) -> list[float]:
        return _local_embed(text)


_provider: EmbeddingProvider | None = None


def get_embedding_provider() -> EmbeddingProvider:
    global _provider
    if _provider is None:
        _provider = GeminiEmbeddingProvider() if settings.gemini_api_key else LocalEmbeddingProvider()
    return _provider


async def embed_text(text: str) -> list[float]:
    return await get_embedding_provider().embed(text)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        # Pad/truncate for local vs gemini mismatch — use min length
        n = min(len(a), len(b))
        if n == 0:
            return 0.0
        a, b = a[:n], b[:n]
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return max(0.0, min(1.0, dot / (na * nb)))
