"""Web research with caching into Novaro Brain — delegates to research engine."""

from __future__ import annotations

import logging
from datetime import timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.brain.embeddings import embed_text, cosine_similarity
from app.services.brain.web_research_engine import (
    _sources_to_context_block,
    expand_queries,
    multi_search,
    run_cited_web_answer,
)
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

FRESHNESS_DAYS = 7


async def get_cached_web_context(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    query: str,
) -> str | None:
    """Return cached web findings if fresh and similar enough."""
    from app.services.brain.web_research_engine import get_fresh_brain_research

    hit = await get_fresh_brain_research(db, team_id=team_id, query=query, min_similarity=0.72)
    if hit:
        return hit.answer_markdown[:4000]

    # Legacy brain_web_cache fallback
    from app.services.brain.embeddings import cosine_similarity, embed_text
    from datetime import timedelta

    query_vec = await embed_text(query)
    team_oid = parse_object_id(team_id)
    cutoff = utc_now() - timedelta(days=FRESHNESS_DAYS)
    cursor = db.brain_web_cache.find({"teamId": team_oid, "fetchedAt": {"$gte": cutoff}}).limit(50)
    docs = await cursor.to_list(50)
    best_score = 0.0
    best_snippet = None
    for doc in docs:
        emb = doc.get("embedding") or []
        if not emb:
            continue
        score = cosine_similarity(query_vec, emb)
        if score > best_score:
            best_score = score
            best_snippet = doc.get("snippet", "")
    if best_score >= 0.75 and best_snippet:
        return best_snippet
    return None


async def search_web_and_cache(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    query: str,
) -> str:
    """Google Custom Search → fetch pages → cache → return context block for prompts."""
    cached = await get_cached_web_context(db, team_id=team_id, query=query)
    if cached:
        return f"WEB RESEARCH (from Novaro Brain cache):\n{cached[:3500]}"

    from app.config import settings

    if not settings.google_search_configured():
        return ""

    queries = expand_queries(query, deep=False)[:2]
    sources = await multi_search(db, team_id=team_id, queries=queries, max_pages=4)
    if not sources:
        return ""

    block = _sources_to_context_block(sources)
    # Legacy store handled inside multi_search cache + run_cited_web_answer path
    return block
