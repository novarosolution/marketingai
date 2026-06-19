"""Unified AI generation helpers — all feature generators route through ai_service."""

from __future__ import annotations

from typing import Any

from app.services.ai_service import (
    SYS,
    AIServiceError,
    async_call_claude,
    extract_json,
)

__all__ = [
    "AIServiceError",
    "SYS",
    "generate_text",
    "generate_json",
    "extract_json",
]


async def generate_text(
    prompt: str,
    *,
    system: str = SYS,
    max_tokens: int = 1200,
) -> str:
    """Single-shot text generation via Claude."""
    return await async_call_claude(
        [{"role": "user", "content": prompt}],
        system=system,
        max_tokens=max_tokens,
    )


async def generate_json(
    prompt: str,
    *,
    system: str = SYS,
    max_tokens: int = 1500,
) -> Any:
    """Generate and parse JSON from Claude."""
    raw = await generate_text(prompt, system=system, max_tokens=max_tokens)
    return extract_json(raw)
