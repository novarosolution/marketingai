"""Memory CRUD — MongoDB store with embeddings."""

from __future__ import annotations

import logging
import re
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.brain.embeddings import cosine_similarity, embed_text
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

COLLECTION = "ai_memories"
_DEDUPE_THRESHOLD = 0.88


def _coll(db: AsyncIOMotorDatabase):
    return getattr(db, COLLECTION)


def _normalize_content(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


async def create_memory(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    content: str,
    scope: str,
    source: str = "explicit",
    client_id: str | None = None,
    importance: float = 0.6,
    confidence: float = 0.85,
    pinned: bool = False,
    conversation_id: str | None = None,
    skip_dedupe: bool = False,
) -> str | None:
    """Store a memory; returns None if deduped against an existing entry."""
    content = _normalize_content(content)
    if len(content) < 3:
        return None

    if scope == "client" and not client_id:
        raise ValueError("clientId required for client-scoped memory")
    if scope == "user" and not user_id:
        raise ValueError("userId required for user-scoped memory")

    if not skip_dedupe:
        dup = await find_duplicate_memory(
            db,
            team_id=team_id,
            content=content,
            scope=scope,
            user_id=user_id,
            client_id=client_id,
        )
        if dup:
            await reinforce_memory(db, dup)
            return dup

    embedding = await embed_text(content)
    now = utc_now()
    doc: dict[str, Any] = {
        "teamId": parse_object_id(team_id),
        "userId": parse_object_id(user_id) if scope == "user" else None,
        "clientId": parse_object_id(client_id) if scope == "client" else None,
        "scope": scope,
        "content": content,
        "source": source,
        "importance": max(0.0, min(1.0, importance)),
        "confidence": max(0.0, min(1.0, confidence)),
        "pinned": pinned,
        "status": "active",
        "embedding": embedding,
        "conversationId": parse_object_id(conversation_id) if conversation_id else None,
        "useCount": 0,
        "lastUsedAt": None,
        "reinforcedAt": now,
        "conflictWith": None,
        "createdAt": now,
        "updatedAt": now,
    }
    conflict_id = await _detect_conflict(db, team_id=team_id, content=content, scope=scope, client_id=client_id, user_id=user_id, embedding=embedding)
    if conflict_id:
        doc["conflictWith"] = parse_object_id(conflict_id)

    result = await _coll(db).insert_one(doc)
    return str(result.inserted_id)


async def find_duplicate_memory(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    content: str,
    scope: str,
    user_id,
    client_id: str | None = None,
) -> str | None:
    """Return existing memory id if content is near-duplicate."""
    embedding = await embed_text(content)
    filt: dict[str, Any] = {
        "teamId": parse_object_id(team_id),
        "scope": scope,
        "status": "active",
    }
    if scope == "user":
        filt["userId"] = parse_object_id(user_id)
    elif scope == "client":
        filt["clientId"] = parse_object_id(client_id)
    else:
        filt["clientId"] = None

    cursor = _coll(db).find(filt).limit(100)
    docs = await cursor.to_list(100)
    norm = _normalize_content(content).lower()
    for doc in docs:
        if _normalize_content(doc.get("content", "")).lower() == norm:
            return str(doc["_id"])
        emb = doc.get("embedding") or []
        if emb and cosine_similarity(embedding, emb) >= _DEDUPE_THRESHOLD:
            return str(doc["_id"])
    return None


async def reinforce_memory(db: AsyncIOMotorDatabase, memory_id: str) -> None:
    now = utc_now()
    await _coll(db).update_one(
        {"_id": parse_object_id(memory_id)},
        {
            "$inc": {"useCount": 1},
            "$set": {"reinforcedAt": now, "updatedAt": now, "lastUsedAt": now},
            "$max": {"importance": 0.95},
        },
    )


async def record_memory_use(db: AsyncIOMotorDatabase, memory_ids: list[str]) -> None:
    if not memory_ids:
        return
    now = utc_now()
    oids = [parse_object_id(mid) for mid in memory_ids]
    await _coll(db).update_many(
        {"_id": {"$in": oids}},
        {
            "$inc": {"useCount": 1},
            "$set": {"lastUsedAt": now, "updatedAt": now},
        },
    )


async def get_memory(db: AsyncIOMotorDatabase, *, team_id, memory_id: str) -> dict | None:
    return await _coll(db).find_one(
        {"_id": parse_object_id(memory_id), "teamId": parse_object_id(team_id), "status": {"$ne": "deleted"}}
    )


async def update_memory(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    memory_id: str,
    content: str | None = None,
    importance: float | None = None,
    pinned: bool | None = None,
    status: str | None = None,
) -> dict | None:
    update: dict[str, Any] = {"updatedAt": utc_now()}
    if content is not None:
        update["content"] = _normalize_content(content)
        update["embedding"] = await embed_text(content)
    if importance is not None:
        update["importance"] = max(0.0, min(1.0, importance))
    if pinned is not None:
        update["pinned"] = pinned
    if status is not None:
        update["status"] = status
    await _coll(db).update_one(
        {"_id": parse_object_id(memory_id), "teamId": parse_object_id(team_id)},
        {"$set": update},
    )
    return await get_memory(db, team_id=team_id, memory_id=memory_id)


async def delete_memory(db: AsyncIOMotorDatabase, *, team_id, memory_id: str) -> bool:
    result = await _coll(db).update_one(
        {"_id": parse_object_id(memory_id), "teamId": parse_object_id(team_id)},
        {"$set": {"status": "deleted", "updatedAt": utc_now()}},
    )
    return result.modified_count > 0


async def reset_client_memories(db: AsyncIOMotorDatabase, *, team_id, client_id: str) -> int:
    result = await _coll(db).update_many(
        {
            "teamId": parse_object_id(team_id),
            "clientId": parse_object_id(client_id),
            "scope": "client",
            "status": {"$ne": "deleted"},
        },
        {"$set": {"status": "deleted", "updatedAt": utc_now()}},
    )
    return result.modified_count


async def purge_client_memories(db: AsyncIOMotorDatabase, client_id: str) -> int:
    result = await _coll(db).delete_many({"clientId": parse_object_id(client_id), "scope": "client"})
    return result.deleted_count


def serialize_memory(doc: dict) -> dict:
    out = {
        "_id": str(doc["_id"]),
        "content": doc.get("content", ""),
        "scope": doc.get("scope", "client"),
        "source": doc.get("source", "chat"),
        "importance": doc.get("importance", 0.5),
        "confidence": doc.get("confidence", 0.8),
        "pinned": doc.get("pinned", False),
        "status": doc.get("status", "active"),
        "clientId": str(doc["clientId"]) if doc.get("clientId") else None,
        "userId": str(doc["userId"]) if doc.get("userId") else None,
        "useCount": doc.get("useCount", 0),
        "lastUsedAt": doc.get("lastUsedAt"),
        "conflictWith": str(doc["conflictWith"]) if doc.get("conflictWith") else None,
        "createdAt": doc.get("createdAt"),
        "updatedAt": doc.get("updatedAt"),
    }
    return out


async def _detect_conflict(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    content: str,
    scope: str,
    client_id: str | None,
    user_id,
    embedding: list[float],
) -> str | None:
    """Flag near-duplicate memories with different content as conflicts."""
    filt: dict[str, Any] = {
        "teamId": parse_object_id(team_id),
        "scope": scope,
        "status": "active",
    }
    if scope == "client":
        filt["clientId"] = parse_object_id(client_id)
    elif scope == "user":
        filt["userId"] = parse_object_id(user_id)

    docs = await _coll(db).find(filt).limit(50).to_list(50)
    norm_new = _normalize_content(content).lower()
    for doc in docs:
        norm_old = _normalize_content(doc.get("content", "")).lower()
        if norm_old == norm_new:
            continue
        emb = doc.get("embedding") or []
        if not emb:
            continue
        sim = cosine_similarity(embedding, emb)
        if sim >= 0.72:
            return str(doc["_id"])
    return None
