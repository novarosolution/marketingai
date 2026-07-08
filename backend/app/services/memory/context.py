"""Inject retrieved memories into AI system prompts."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.memory import MemoryRecallItem
from app.services.memory.search import matches_to_recall_items, retrieve_memories


async def build_memory_context(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    query: str,
    client_id: str | None = None,
    limit: int = 8,
) -> tuple[str, list[MemoryRecallItem]]:
    """Return formatted memory block + recall items for UI transparency."""
    matches = await retrieve_memories(
        db,
        team_id=team_id,
        user_id=user_id,
        query=query,
        client_id=client_id,
        limit=limit,
    )
    if not matches:
        return "", []

    recall = matches_to_recall_items(matches)
    lines = [
        "LONG-TERM MEMORY (apply these preferences and client history automatically; do not contradict pinned items):"
    ]
    for m in matches:
        prefix = f"[{m.scope.upper()}]"
        if m.pinned:
            prefix += " (pinned)"
        lines.append(f"- {prefix} {m.content[:500]}")

    return "\n".join(lines), recall


async def enrich_system_with_memory(
    db: AsyncIOMotorDatabase,
    system: str,
    *,
    team_id,
    user_id,
    query: str,
    client_id: str | None = None,
) -> tuple[str, list[MemoryRecallItem]]:
    block, recall = await build_memory_context(
        db,
        team_id=team_id,
        user_id=user_id,
        query=query,
        client_id=client_id,
    )
    if not block:
        return system, []
    return f"{system.strip()}\n\n{block}", recall
