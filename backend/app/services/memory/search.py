"""Semantic memory retrieval with strict scope isolation."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.memory import MemoryRecallItem
from app.services.brain.embeddings import cosine_similarity, embed_text
from app.services.context_retrieval.constants import (
    MEMORY_CANDIDATE_MULTIPLIER,
    MEMORY_RELEVANCE_THRESHOLD,
)
from app.services.context_retrieval.rerank import hybrid_relevance
from app.services.memory.store import COLLECTION, record_memory_use, serialize_memory, _coll
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)


@dataclass
class MemoryMatch:
    memory_id: str
    content: str
    scope: str
    source: str
    score: float
    importance: float
    pinned: bool
    client_id: str | None = None


async def retrieve_memories(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    query: str,
    client_id: str | None = None,
    limit: int = 8,
    min_score: float = 0.28,
    rerank: bool = True,
) -> list[MemoryMatch]:
    """
    Retrieve relevant memories for an AI turn.
    Client memories NEVER cross clients — strict filter on clientId.
    """
    threshold = min_score if min_score > 0 else (MEMORY_RELEVANCE_THRESHOLD if rerank else 0.0)
    candidate_cap = limit * MEMORY_CANDIDATE_MULTIPLIER if rerank else limit
    team_oid = parse_object_id(team_id)
    user_oid = parse_object_id(user_id)
    query_vec = await embed_text(query)

    # Pinned memories always apply (within scope)
    pinned_filt: dict = {
        "teamId": team_oid,
        "status": "active",
        "pinned": True,
        "$or": [
            {"scope": "agency"},
            {"scope": "user", "userId": user_oid},
        ],
    }
    if client_id:
        pinned_filt["$or"].append(
            {"scope": "client", "clientId": parse_object_id(client_id)}
        )

    pinned_docs = await _coll(db).find(pinned_filt).limit(6).to_list(6)
    pinned_ids = {str(d["_id"]) for d in pinned_docs}

    # Active memories in scope
    scope_filt: dict = {
        "teamId": team_oid,
        "status": "active",
        "$or": [
            {"scope": "agency"},
            {"scope": "user", "userId": user_oid},
        ],
    }
    if client_id:
        scope_filt["$or"].append({"scope": "client", "clientId": parse_object_id(client_id)})

    docs = await _coll(db).find(scope_filt).sort("importance", -1).limit(150).to_list(150)

    now = datetime.utcnow()
    scored: list[tuple[float, dict]] = []

    for doc in docs:
        mid = str(doc["_id"])
        emb = doc.get("embedding") or []
        if not emb:
            continue
        sim = cosine_similarity(query_vec, emb)
        importance = float(doc.get("importance") or 0.5)
        use_count = int(doc.get("useCount") or 0)
        reinforced = doc.get("reinforcedAt") or doc.get("createdAt")
        recency_boost = 0.0
        if reinforced:
            try:
                if isinstance(reinforced, datetime):
                    days = (now - reinforced.replace(tzinfo=None)).days
                else:
                    days = 30
                if days <= 7:
                    recency_boost = 0.12
                elif days <= 30:
                    recency_boost = 0.06
            except Exception:
                pass

        score = sim * 0.55 + importance * 0.3 + min(use_count, 10) * 0.015 + recency_boost
        if doc.get("pinned"):
            score = max(score, 0.95)
        if mid in pinned_ids:
            score = max(score, 0.98)

        # Decay archived candidates inline — skip low-score stale
        last_used = doc.get("lastUsedAt") or doc.get("createdAt")
        if last_used and not doc.get("pinned"):
            try:
                lu = last_used if isinstance(last_used, datetime) else None
                if lu and (now - lu.replace(tzinfo=None)).days > 120 and importance < 0.35:
                    continue
            except Exception:
                pass

        if score >= (0.15 if rerank else min_score) or doc.get("pinned"):
            scored.append((score, doc))

    scored.sort(key=lambda x: x[0], reverse=True)
    seen: set[str] = set()
    candidates: list[MemoryMatch] = []

    # Pinned first
    for doc in pinned_docs:
        mid = str(doc["_id"])
        if mid in seen:
            continue
        seen.add(mid)
        candidates.append(_doc_to_match(doc, 0.99))

    for score, doc in scored:
        mid = str(doc["_id"])
        if mid in seen:
            continue
        seen.add(mid)
        candidates.append(_doc_to_match(doc, score))
        if len(candidates) >= candidate_cap:
            break

    if rerank and candidates:
        reranked: list[tuple[float, MemoryMatch]] = []
        for m in candidates:
            rel = hybrid_relevance(query, m.content, m.score, pinned=m.pinned)
            if rel >= threshold or m.pinned:
                reranked.append((rel, MemoryMatch(
                    memory_id=m.memory_id,
                    content=m.content,
                    scope=m.scope,
                    source=m.source,
                    score=rel,
                    importance=m.importance,
                    pinned=m.pinned,
                    client_id=m.client_id,
                )))
        reranked.sort(key=lambda x: x[0], reverse=True)
        matches = [m for _, m in reranked[:limit]]
    else:
        matches = [m for m in candidates if m.score >= threshold or m.pinned][:limit]

    if matches:
        await record_memory_use(db, [m.memory_id for m in matches[:limit]])

    return matches[:limit]


def _doc_to_match(doc: dict, score: float) -> MemoryMatch:
    return MemoryMatch(
        memory_id=str(doc["_id"]),
        content=doc.get("content", ""),
        scope=doc.get("scope", "client"),
        source=doc.get("source", "chat"),
        score=score,
        importance=float(doc.get("importance") or 0.5),
        pinned=bool(doc.get("pinned")),
        client_id=str(doc["clientId"]) if doc.get("clientId") else None,
    )


def matches_to_recall_items(matches: list[MemoryMatch]) -> list[MemoryRecallItem]:
    return [
        MemoryRecallItem(
            _id=m.memory_id,
            content=m.content[:300],
            scope=m.scope,  # type: ignore[arg-type]
            source=m.source,  # type: ignore[arg-type]
            importance=m.importance,
            pinned=m.pinned,
            clientId=m.client_id,
        )
        for m in matches
    ]


async def list_memories(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    scope: str | None = None,
    client_id: str | None = None,
    search: str = "",
    status: str = "active",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    filt: dict = {"teamId": parse_object_id(team_id), "status": status}
    if scope == "client" and client_id:
        filt["scope"] = "client"
        filt["clientId"] = parse_object_id(client_id)
    elif scope == "user":
        filt["scope"] = "user"
        filt["userId"] = parse_object_id(user_id)
    elif scope == "agency":
        filt["scope"] = "agency"
    elif scope == "client":
        filt["scope"] = "client"
    elif client_id:
        filt["$or"] = [
            {"scope": "client", "clientId": parse_object_id(client_id)},
            {"scope": "agency"},
            {"scope": "user", "userId": parse_object_id(user_id)},
        ]
    else:
        filt["$or"] = [
            {"scope": "agency"},
            {"scope": "user", "userId": parse_object_id(user_id)},
        ]

    if search.strip():
        filt["content"] = {"$regex": search.strip()[:80], "$options": "i"}

    total = await _coll(db).count_documents(filt)
    skip = max(0, (page - 1) * page_size)
    docs = (
        await _coll(db)
        .find(filt)
        .sort([("pinned", -1), ("importance", -1), ("updatedAt", -1)])
        .skip(skip)
        .limit(page_size)
        .to_list(page_size)
    )
    return [serialize_memory(d) for d in docs], total


async def list_conflicts(db: AsyncIOMotorDatabase, *, team_id) -> list[dict]:
    filt = {
        "teamId": parse_object_id(team_id),
        "status": "active",
        "conflictWith": {"$ne": None},
    }
    docs = await _coll(db).find(filt).limit(30).to_list(30)
    pairs: list[dict] = []
    seen: set[str] = set()
    for doc in docs:
        mid = str(doc["_id"])
        cid = str(doc.get("conflictWith"))
        key = tuple(sorted([mid, cid]))
        if key in seen:
            continue
        seen.add(key)
        other = await _coll(db).find_one({"_id": parse_object_id(cid)})
        if other:
            pairs.append(
                {
                    "memoryA": serialize_memory(doc),
                    "memoryB": serialize_memory(other),
                }
            )
    return pairs
