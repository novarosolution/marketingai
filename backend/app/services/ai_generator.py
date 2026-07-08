"""Unified AI generation helpers — routes through multi-model cascade."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.ai_cascade import cascade_generate_json, cascade_generate_text
from app.services.ai_service import (
    SYS,
    AIServiceError,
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
    feature: str = "generic",
    db: AsyncIOMotorDatabase | None = None,
    team_id=None,
    client_id: str | None = None,
    user_id=None,
) -> str:
    text, _ = await cascade_generate_text(
        db,
        prompt,
        system=system,
        max_tokens=max_tokens,
        feature=feature,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    return text


async def generate_json(
    prompt: str,
    *,
    system: str = SYS,
    max_tokens: int = 1500,
    feature: str = "generic",
    db: AsyncIOMotorDatabase | None = None,
    team_id=None,
    client_id: str | None = None,
    user_id=None,
) -> Any:
    data, _ = await cascade_generate_json(
        db,
        prompt,
        system=system,
        max_tokens=max_tokens,
        feature=feature,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    return data
