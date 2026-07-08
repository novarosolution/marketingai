"""Simple in-memory cache for AI text responses."""

from __future__ import annotations

import hashlib
import time
from typing import Any

_CACHE: dict[str, tuple[float, str]] = {}
_TTL_SECONDS = 3600
_MAX_ENTRIES = 500


def _cache_key(feature: str, system: str, prompt: str, mode: str) -> str:
    raw = f"{feature}|{mode}|{system[:2000]}|{prompt}"
    return hashlib.sha256(raw.encode()).hexdigest()


def get_cached_text(feature: str, system: str, prompt: str, mode: str) -> str | None:
    key = _cache_key(feature, system, prompt, mode)
    entry = _CACHE.get(key)
    if not entry:
        return None
    ts, text = entry
    if time.time() - ts > _TTL_SECONDS:
        _CACHE.pop(key, None)
        return None
    return text


def set_cached_text(feature: str, system: str, prompt: str, mode: str, text: str) -> None:
    if len(_CACHE) >= _MAX_ENTRIES:
        oldest = min(_CACHE.items(), key=lambda x: x[1][0])
        _CACHE.pop(oldest[0], None)
    key = _cache_key(feature, system, prompt, mode)
    _CACHE[key] = (time.time(), text)


def clear_ai_cache() -> None:
    _CACHE.clear()
