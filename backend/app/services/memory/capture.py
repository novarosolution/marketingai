"""Automatic and explicit memory capture from chat."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.memory.store import create_memory

logger = logging.getLogger(__name__)

REMEMBER_PATTERNS = [
    re.compile(r"^remember(?:\s+that|\s*:|\s+this)\s+(.+)$", re.I),
    re.compile(r"^please remember(?:\s+that|\s*:|\s+this)\s+(.+)$", re.I),
    re.compile(r"^don'?t forget(?:\s+that|\s*:|\s+this)\s+(.+)$", re.I),
    re.compile(r"^save to memory(?:\s*:|\s+that|\s+this)\s+(.+)$", re.I),
]

FORGET_PATTERNS = [
    re.compile(r"^forget(?:\s+that|\s*:|\s+this)\s+(.+)$", re.I),
    re.compile(r"^please forget(?:\s+that|\s*:|\s+this)\s+(.+)$", re.I),
]


def parse_remember_intent(message: str) -> str | None:
    text = message.strip()
    for pat in REMEMBER_PATTERNS:
        m = pat.match(text)
        if m:
            fact = m.group(1).strip().rstrip(".")
            if len(fact) >= 3:
                return fact
    return None


def parse_forget_intent(message: str) -> str | None:
    text = message.strip()
    for pat in FORGET_PATTERNS:
        m = pat.match(text)
        if m:
            return m.group(1).strip().rstrip(".")
    return None


async def save_explicit_memory(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    content: str,
    client_id: str | None = None,
    conversation_id: str | None = None,
) -> str:
    """Save user-initiated 'remember that ...' memory."""
    scope = "client" if client_id else "user"
    mid = await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content=content,
        scope=scope,
        source="explicit",
        client_id=client_id,
        importance=0.85,
        confidence=1.0,
        pinned=False,
        conversation_id=conversation_id,
    )
    return mid or ""


async def extract_and_store_memories(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    user_message: str,
    assistant_reply: str,
    client_id: str | None = None,
    conversation_id: str | None = None,
) -> list[str]:
    """
    After a chat turn, extract durable facts worth remembering.
    Uses free-tier cascade; returns list of created memory ids.
    """
    if len(user_message.strip()) < 8 and len(assistant_reply.strip()) < 20:
        return []

    from app.services.ai_cascade import cascade_generate_text

    prompt = f"""Analyze this agency chat exchange and extract 0-3 DURABLE facts worth remembering long-term.
Only include preferences, client decisions, audience insights, brand constraints, or what worked/failed.
Skip greetings, one-off questions, and transient task details.

USER: {user_message[:800]}
ASSISTANT: {assistant_reply[:1200]}

Return JSON only:
{{"memories": [{{"content": "...", "scope": "user|client|agency", "importance": 0.0-1.0}}]}}

Rules:
- scope=user for personal working style/preferences of the team member
- scope=client for facts about the selected client only
- scope=agency for team-wide norms/processes
- Empty array if nothing durable"""

    try:
        raw, _ = await cascade_generate_text(
            db,
            prompt,
            system="You extract long-term memory facts for a marketing agency AI. JSON only.",
            max_tokens=600,
            feature="generic",
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            skip_brain=True,
            force_mode="free-only",
        )
        data = _parse_json(raw)
    except Exception as exc:
        logger.debug("Memory extraction failed: %s", exc)
        return []

    created: list[str] = []
    for item in (data or {}).get("memories") or []:
        content = (item.get("content") or "").strip()
        if len(content) < 8:
            continue
        scope = item.get("scope", "client")
        if scope not in ("user", "client", "agency"):
            scope = "client" if client_id else "user"
        if scope == "client" and not client_id:
            scope = "user"
        importance = float(item.get("importance") or 0.55)
        mid = await create_memory(
            db,
            team_id=team_id,
            user_id=user_id,
            content=content,
            scope=scope,
            source="inferred",
            client_id=client_id if scope == "client" else None,
            importance=importance,
            confidence=0.75,
            conversation_id=conversation_id,
        )
        if mid:
            created.append(mid)
    return created


def _parse_json(raw: str) -> dict[str, Any]:
    cleaned = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)
