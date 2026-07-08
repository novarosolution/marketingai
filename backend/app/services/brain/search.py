"""Semantic search over Novaro Brain knowledge."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.brain.embeddings import cosine_similarity, embed_text
from app.services.context_retrieval.constants import (
    BRAIN_CANDIDATE_MULTIPLIER,
    BRAIN_RELEVANCE_THRESHOLD,
)
from app.services.context_retrieval.rerank import hybrid_relevance, lexical_overlap
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

DEFAULT_CONFIDENCE_THRESHOLD = 0.78


@dataclass
class BrainMatch:
    entry_id: str
    question: str
    answer: str
    score: float
    kind: str
    sources: list[dict]


async def search_brain(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    query: str,
    client_id: str | None = None,
    task_type: str | None = None,
    limit: int = 5,
    min_score: float = 0.0,
    rerank: bool = True,
) -> list[BrainMatch]:
    """Vector search — Atlas Vector Search in prod; cosine fallback locally."""
    query_vec = await embed_text(query)
    team_oid = parse_object_id(team_id)
    candidate_limit = limit * BRAIN_CANDIDATE_MULTIPLIER if rerank else limit
    threshold = min_score if min_score > 0 else (BRAIN_RELEVANCE_THRESHOLD if rerank else 0.0)

    filt: dict = {
        "teamId": team_oid,
        "status": {"$ne": "deleted"},
        "quality": {"$in": ["accepted", "edited"]},
        "excludeFromAuto": {"$ne": True},
    }
    and_clauses: list[dict] = []
    if client_id:
        and_clauses.append(
            {
                "$or": [
                    {"clientId": parse_object_id(client_id)},
                    {"clientId": None, "kind": {"$in": ["marketing", "document"]}},
                    {"kind": "marketing"},
                ]
            }
        )
    if task_type:
        and_clauses.append(
            {"$or": [{"taskType": task_type}, {"taskType": "generic"}, {"kind": "marketing"}]}
        )
    if and_clauses:
        filt["$and"] = and_clauses

    # Try Atlas Vector Search if index exists (prod)
    try:
        pipeline = [
            {
                "$vectorSearch": {
                    "index": "brain_knowledge_vector",
                    "path": "embedding",
                    "queryVector": query_vec,
                    "numCandidates": max(50, candidate_limit * 8),
                    "limit": candidate_limit,
                    "filter": {"teamId": team_oid, "status": {"$ne": "deleted"}},
                }
            },
            {"$addFields": {"score": {"$meta": "vectorSearchScore"}}},
            {"$match": {"score": {"$gte": min_score}}},
        ]
        rows = await db.brain_knowledge.aggregate(pipeline).to_list(candidate_limit)
        rows = [r for r in rows if r.get("status") != "deleted"]
        if rows:
            return _finalize_matches(query, [_row_to_match(r) for r in rows], limit, threshold, rerank)
    except Exception as exc:
        logger.debug("Atlas vector search unavailable: %s", exc)

    # Local cosine fallback
    cursor = db.brain_knowledge.find(filt).sort("score", -1).limit(200)
    docs = await cursor.to_list(200)
    scored: list[tuple[float, dict]] = []
    for doc in docs:
        emb = doc.get("embedding") or []
        if not emb:
            continue
        score = cosine_similarity(query_vec, emb)
        if doc.get("pinned"):
            score = min(1.0, score + 0.15)
        if doc.get("verified"):
            score = min(1.0, score + 0.08)
        if score >= min_score:
            scored.append((score, doc))
    scored.sort(key=lambda x: x[0], reverse=True)
    raw = [_row_to_match({**d, "score": s}) for s, d in scored[:candidate_limit]]
    return _finalize_matches(query, raw, limit, threshold, rerank)


def _finalize_matches(
    query: str,
    matches: list[BrainMatch],
    limit: int,
    threshold: float,
    rerank: bool,
) -> list[BrainMatch]:
    if not matches or not rerank:
        return [m for m in matches if m.score >= threshold][:limit]

    reranked: list[tuple[float, BrainMatch]] = []
    for m in matches:
        text = f"{m.question} {m.answer}"
        rel = hybrid_relevance(query, text, m.score, client_boost=m.kind == "document")
        lex = lexical_overlap(query, text)
        if lex < 0.06 and rel < 0.52:
            continue
        if rel >= threshold:
            reranked.append((rel, BrainMatch(
                entry_id=m.entry_id,
                question=m.question,
                answer=m.answer,
                score=rel,
                kind=m.kind,
                sources=m.sources,
            )))

    reranked.sort(key=lambda x: x[0], reverse=True)
    seen: set[str] = set()
    out: list[BrainMatch] = []
    for _, m in reranked:
        key = m.entry_id
        if key in seen:
            continue
        seen.add(key)
        out.append(m)
        if len(out) >= limit:
            break
    return out


def _row_to_match(row: dict) -> BrainMatch:
    return BrainMatch(
        entry_id=str(row["_id"]),
        question=row.get("question", ""),
        answer=row.get("answer", ""),
        score=float(row.get("score", 0)),
        kind=row.get("kind", "qa"),
        sources=row.get("sources") or [],
    )


async def best_brain_match(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    query: str,
    client_id: str | None = None,
    task_type: str | None = None,
    threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> BrainMatch | None:
    team_oid = parse_object_id(team_id)
    norm = query.strip().lower()

    # Exact question reuse — highest confidence, works without vector API
    exact_filt: dict = {
        "teamId": team_oid,
        "status": {"$ne": "deleted"},
        "quality": {"$in": ["accepted", "edited"]},
        "excludeFromAuto": {"$ne": True},
    }
    exact_docs = await db.brain_knowledge.find(exact_filt).limit(500).to_list(500)
    for doc in exact_docs:
        if doc.get("status") == "deleted" or doc.get("excludeFromAuto"):
            continue
        if doc.get("kind") == "web":
            from app.services.brain.web_freshness import is_entry_stale

            if is_entry_stale(doc):
                continue
        if doc.get("question", "").strip().lower() == norm:
            score = 1.0
            if doc.get("pinned"):
                score = 1.0
            return _row_to_match({**doc, "score": score})

    matches = await search_brain(
        db,
        team_id=team_id,
        query=query,
        client_id=client_id,
        task_type=task_type,
        limit=3,
    )
    if not matches or matches[0].score < threshold:
        return None
    top = matches[0]
    # Re-fetch stale time-sensitive web entries via orchestrator — skip auto-answer
    team_oid = parse_object_id(team_id)
    doc = await db.brain_knowledge.find_one(
        {"_id": parse_object_id(top.entry_id), "status": {"$ne": "deleted"}}
    )
    if not doc:
        return None
    if doc.get("kind") == "web":
        from app.services.brain.web_freshness import is_entry_stale, is_time_sensitive

        if is_entry_stale(doc) and is_time_sensitive(query):
            return None
    return top
