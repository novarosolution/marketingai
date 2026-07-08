"""Strong web research — multi-search, page extraction, cited synthesis, Brain storage."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.brain.embeddings import cosine_similarity, embed_text
from app.services.brain.knowledge import store_knowledge
from app.services.brain.web_extract import fetch_page_text
from app.services.brain.web_freshness import (
    fresh_until_for_query,
    is_entry_stale,
    is_time_sensitive,
)
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

MAX_PAGES_PER_QUERY = 3
MAX_QUERIES_NORMAL = 3
MAX_QUERIES_DEEP = 6


@dataclass
class WebSource:
    title: str
    url: str
    snippet: str = ""
    excerpt: str = ""
    query: str = ""
    fetched_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "web",
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet[:400],
            "excerpt": self.excerpt[:600],
            "query": self.query,
            "date": self.fetched_at,
        }


@dataclass
class CitedResearchResult:
    answer_markdown: str
    sources: list[dict[str, Any]]
    queries_run: list[str]
    from_cache: bool = False
    time_sensitive: bool = False
    trace: dict[str, Any] = field(default_factory=dict)
    knowledge_id: str | None = None


@dataclass
class DeepResearchResult:
    report_markdown: str
    sources: list[dict[str, Any]]
    queries_run: list[str]
    trace: dict[str, Any] = field(default_factory=dict)
    knowledge_id: str | None = None


def expand_queries(topic: str, *, deep: bool = False, client_name: str = "") -> list[str]:
    base = topic.strip()
    if deep:
        seeds = [
            base,
            f"{base} market trends analysis",
            f"{base} statistics data",
            f"{base} best practices guide",
            f"{base} competitor landscape",
            f"{base} opportunities risks",
        ]
    else:
        seeds = [
            base,
            f"{base} overview facts",
            f"{base} latest updates" if is_time_sensitive(base) else f"{base} key insights",
        ]
    if client_name:
        seeds[0] = f"{base} {client_name}"
    seen: set[str] = set()
    out: list[str] = []
    for q in seeds:
        qn = q.strip().lower()
        if qn and qn not in seen:
            seen.add(qn)
            out.append(q.strip())
    limit = MAX_QUERIES_DEEP if deep else MAX_QUERIES_NORMAL
    return out[:limit]


async def google_search(query: str, *, num: int = 5) -> list[WebSource]:
    if not settings.google_search_configured():
        return []
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            res = await client.get(
                "https://www.googleapis.com/customsearch/v1",
                params={
                    "key": settings.google_search_api_key,
                    "cx": settings.google_cse_id,
                    "q": query[:200],
                    "num": min(num, 10),
                },
            )
            if res.status_code >= 400:
                logger.warning("Google search failed: %s", res.status_code)
                return []
            data = res.json()
    except Exception as exc:
        logger.warning("Web search error: %s", exc)
        return []

    now = utc_now().isoformat()
    out: list[WebSource] = []
    for item in (data.get("items") or [])[:num]:
        out.append(
            WebSource(
                title=item.get("title", "")[:200],
                url=item.get("link", ""),
                snippet=item.get("snippet", "")[:500],
                query=query,
                fetched_at=now,
            )
        )
    return out


async def enrich_sources_with_content(sources: list[WebSource], *, max_pages: int = 5) -> list[WebSource]:
    """Fetch full page text for top unique URLs."""
    seen: set[str] = set()
    unique: list[WebSource] = []
    for s in sources:
        if not s.url or s.url in seen:
            continue
        seen.add(s.url)
        unique.append(s)
        if len(unique) >= max_pages:
            break

    async def _fetch(s: WebSource) -> WebSource:
        excerpt = await fetch_page_text(s.url)
        if excerpt:
            s.excerpt = excerpt
        return s

    if not unique:
        return sources
    enriched = await asyncio.gather(*[_fetch(s) for s in unique])
    by_url = {s.url: s for s in enriched}
    return [by_url.get(s.url, s) if s.url in by_url else s for s in sources]


async def multi_search(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    queries: list[str],
    fetch_pages: bool = True,
    max_pages: int = 5,
) -> list[WebSource]:
    """Run multiple Google searches, dedupe by URL, optionally fetch page content."""
    all_sources: list[WebSource] = []
    seen_urls: set[str] = set()

    for q in queries:
        hits = await google_search(q)
        for s in hits:
            if s.url and s.url not in seen_urls:
                seen_urls.add(s.url)
                all_sources.append(s)

    if fetch_pages and all_sources:
        all_sources = await enrich_sources_with_content(all_sources, max_pages=max_pages)

    # Cache raw block for similarity lookup
    if all_sources:
        block = _sources_to_context_block(all_sources)
        embedding = await embed_text(queries[0] + " " + block[:2000])
        await db.brain_web_cache.insert_one(
            {
                "teamId": parse_object_id(team_id),
                "query": queries[0],
                "queries": queries,
                "snippet": block,
                "sources": [s.to_dict() for s in all_sources],
                "embedding": embedding,
                "fetchedAt": utc_now(),
            }
        )

    return all_sources


def _sources_to_context_block(sources: list[WebSource]) -> str:
    lines: list[str] = ["WEB RESEARCH SOURCES:"]
    for i, s in enumerate(sources, 1):
        body = s.excerpt or s.snippet or ""
        lines.append(f"[{i}] {s.title}\nURL: {s.url}\n{body[:1200]}")
    return "\n\n".join(lines)


def _format_sources_footer(sources: list[WebSource]) -> str:
    if not sources:
        return ""
    lines = ["\n\n---\n**Sources:**"]
    for i, s in enumerate(sources, 1):
        title = s.title or s.url
        lines.append(f"{i}. [{title}]({s.url})")
    return "\n".join(lines)


async def get_fresh_brain_research(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    query: str,
    min_similarity: float = 0.78,
) -> CitedResearchResult | None:
    """Return cached Brain web research if fresh and similar."""
    query_vec = await embed_text(query)
    team_oid = parse_object_id(team_id)
    cursor = db.brain_knowledge.find(
        {
            "teamId": team_oid,
            "kind": "web",
            "status": {"$ne": "deleted"},
            "quality": {"$in": ["accepted", "edited"]},
        }
    ).limit(80)
    docs = await cursor.to_list(80)

    best_score = 0.0
    best_doc = None
    for doc in docs:
        if is_entry_stale(doc):
            continue
        emb = doc.get("embedding") or []
        if not emb:
            continue
        score = cosine_similarity(query_vec, emb)
        if score > best_score:
            best_score = score
            best_doc = doc

    if not best_doc or best_score < min_similarity:
        return None

    answer = best_doc.get("answer", "")
    sources = best_doc.get("sources") or []
    return CitedResearchResult(
        answer_markdown=answer,
        sources=sources,
        queries_run=[best_doc.get("question", query)],
        from_cache=True,
        time_sensitive=is_time_sensitive(query),
        knowledge_id=str(best_doc["_id"]),
        trace={
            "webResearchUsed": True,
            "webFromCache": True,
            "brainConfidence": best_score,
            "brainKnowledgeId": str(best_doc["_id"]),
        },
    )


async def store_research_in_brain(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    query: str,
    answer: str,
    sources: list[WebSource],
    client_id: str | None = None,
    deep: bool = False,
) -> str:
    sensitive = is_time_sensitive(query)
    fresh_until = fresh_until_for_query(query)
    now_iso = utc_now().isoformat()
    source_dicts = [s.to_dict() for s in sources]
    for sd in source_dicts:
        sd["date"] = sd.get("date") or now_iso

    tags = ["web-research", "deep-research" if deep else "web-answer"]
    if sensitive:
        tags.append("time-sensitive")

    return await store_knowledge(
        db,
        team_id=team_id,
        question=query.strip(),
        answer=answer.strip(),
        kind="web",
        task_type="chat" if not deep else "strategy",
        client_id=client_id,
        quality="accepted",
        status="approved",
        sources=source_dicts,
        tags=tags,
        verified=False,
        source_provider="google_cse",
        source_mode="deep-research" if deep else "web-cited",
        fresh_until=fresh_until,
        source_date=now_iso[:10],
    )


async def synthesize_cited_answer(
    db: AsyncIOMotorDatabase,
    *,
    query: str,
    sources: list[WebSource],
    team_id,
    user_id,
    client_id: str | None,
    system: str = "",
) -> tuple[str, dict[str, Any]]:
    from app.services.ai_cascade import cascade_generate_text

    context = _sources_to_context_block(sources)
    prompt = f"""User question: {query}

Use ONLY the sources below. Write a clear, helpful answer in markdown.
- Cite sources inline as markdown links: [Source title](url) — at least one citation per major claim.
- If sources conflict, note the uncertainty.
- Do not invent facts not supported by the sources.
- End with a short "Key sources" bullet list of linked titles.

SOURCES:
{context or "No sources available — say you could not find current web data and suggest configuring Google Custom Search."}"""

    answer, trace = await cascade_generate_text(
        db,
        prompt,
        system=system or "You are Novaro AI. Synthesize web research with accurate markdown citations.",
        max_tokens=1400,
        feature="chat",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        skip_brain=True,
        force_mode="free-only" if not is_time_sensitive(query) else None,
    )

    # Ensure clickable sources footer if model omitted links
    if sources and "](http" not in answer:
        answer = answer.strip() + _format_sources_footer(sources)

    trace["webResearchUsed"] = True
    trace["webSourceCount"] = len(sources)
    return answer.strip(), trace


async def run_cited_web_answer(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    query: str,
    client_id: str | None = None,
    system: str = "",
    force_refresh: bool = False,
) -> CitedResearchResult:
    """
    Normal web research path: 1–3 searches, page extract, cited synthesis.
    Uses Brain cache when fresh; re-checks when time-sensitive and stale.
    """
    sensitive = is_time_sensitive(query)

    if not force_refresh:
        cached = await get_fresh_brain_research(db, team_id=team_id, query=query)
        if cached:
            return cached
        # Stale time-sensitive: fall through to re-research
        stale_hit = await _find_stale_web_entry(db, team_id=team_id, query=query)
        if stale_hit and not sensitive:
            # Evergreen stale still usable with warning — re-fetch only if forced
            pass

    queries = expand_queries(query, deep=False)
    sources = await multi_search(db, team_id=team_id, queries=queries, max_pages=5)

    if not sources:
        msg = (
            "I couldn't run web research — Google Custom Search is not configured or returned no results. "
            "Add `GOOGLE_SEARCH_API_KEY` and `GOOGLE_CSE_ID` in backend settings."
        )
        return CitedResearchResult(
            answer_markdown=msg,
            sources=[],
            queries_run=queries,
            time_sensitive=sensitive,
            trace={"webResearchUsed": False, "webConfigured": settings.google_search_configured()},
        )

    answer, trace = await synthesize_cited_answer(
        db,
        query=query,
        sources=sources,
        team_id=team_id,
        user_id=user_id,
        client_id=client_id,
        system=system,
    )

    kid = await store_research_in_brain(
        db,
        team_id=team_id,
        query=query,
        answer=answer,
        sources=sources,
        client_id=client_id,
        deep=False,
    )
    trace["brainStored"] = True
    trace["brainKnowledgeId"] = kid
    trace["timeSensitive"] = sensitive
    trace["freshUntil"] = fresh_until_for_query(query).isoformat()

    return CitedResearchResult(
        answer_markdown=answer,
        sources=[s.to_dict() for s in sources],
        queries_run=queries,
        time_sensitive=sensitive,
        trace=trace,
        knowledge_id=kid,
    )


async def _find_stale_web_entry(db, *, team_id, query: str):
    query_vec = await embed_text(query)
    team_oid = parse_object_id(team_id)
    docs = await db.brain_knowledge.find({"teamId": team_oid, "kind": "web"}).limit(50).to_list(50)
    best = None
    best_score = 0.0
    for doc in docs:
        if not is_entry_stale(doc):
            continue
        emb = doc.get("embedding") or []
        if not emb:
            continue
        score = cosine_similarity(query_vec, emb)
        if score > best_score:
            best_score = score
            best = doc
    return best if best_score >= 0.75 else None


async def synthesize_deep_report(
    db: AsyncIOMotorDatabase,
    *,
    topic: str,
    sources: list[WebSource],
    team_id,
    user_id,
    client_id: str | None,
    client_name: str,
    brain_context: str = "",
) -> tuple[str, dict[str, Any]]:
    from app.services.ai_cascade import cascade_generate_text
    from app.services.ai_client_context import ROLE_STRATEGIST, build_client_system, prepare_client_ai

    pkg = await prepare_client_ai(db, client_id) if client_id else None
    system = build_client_system(ROLE_STRATEGIST, pkg) if pkg else ROLE_STRATEGIST

    context = _sources_to_context_block(sources)
    prompt = f"""Research topic: {topic}
Client: {client_name or "Agency client"}

WEB SOURCES (use for all factual claims — cite inline as [title](url)):
{context}

{brain_context}

Write a structured research report in markdown:
# Executive summary
## Key findings
## Recommendations
## Risks & caveats
## Methodology (queries run, source count)

Every section must include inline markdown links to sources where claims are made.
Label estimates and uncertainties clearly."""

    report, trace = await cascade_generate_text(
        db,
        prompt,
        system=system,
        max_tokens=2800,
        feature="strategy",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        skip_brain=True,
        force_mode="claude-only",
    )

    if sources and "](http" not in report:
        report = report.strip() + _format_sources_footer(sources)

    trace["webResearchUsed"] = True
    trace["webSourceCount"] = len(sources)
    trace["mode"] = "deep-research"
    return report.strip(), trace


async def run_deep_research_report(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    topic: str,
    client_id: str | None = None,
    client_name: str = "",
    force_refresh: bool = True,
) -> DeepResearchResult:
    """Full report: 4–6 searches, page extraction, structured cited synthesis."""
    from app.services.brain.rag import build_rag_context

    if not force_refresh:
        cached = await get_fresh_brain_research(db, team_id=team_id, query=f"DEEP: {topic}")
        if cached:
            return DeepResearchResult(
                report_markdown=cached.answer_markdown,
                sources=cached.sources,
                queries_run=cached.queries_run,
                trace=cached.trace,
                knowledge_id=cached.knowledge_id,
            )

    queries = expand_queries(topic, deep=True, client_name=client_name)
    sources = await multi_search(db, team_id=team_id, queries=queries, max_pages=8)

    rag_block, brain_sources = await build_rag_context(
        db,
        team_id=team_id,
        query=topic,
        client_id=client_id,
        task_type="strategy",
        limit=3,
    )

    if not sources and not rag_block:
        report = (
            f"# Research: {topic}\n\n"
            "No web sources were retrieved. Configure Google Custom Search or try a broader topic."
        )
        return DeepResearchResult(
            report_markdown=report,
            sources=[],
            queries_run=queries,
            trace={"webResearchUsed": False},
        )

    report, trace = await synthesize_deep_report(
        db,
        topic=topic,
        sources=sources,
        team_id=team_id,
        user_id=user_id,
        client_id=client_id,
        client_name=client_name,
        brain_context=rag_block,
    )

    all_sources = [s.to_dict() for s in sources] + [
        {"type": "brain", "title": s.get("title", ""), "url": "", "entryId": s.get("entryId")}
        for s in brain_sources
    ]

    kid = await store_research_in_brain(
        db,
        team_id=team_id,
        query=f"DEEP: {topic}",
        answer=report,
        sources=sources,
        client_id=client_id,
        deep=True,
    )
    trace["brainStored"] = True
    trace["brainKnowledgeId"] = kid

    return DeepResearchResult(
        report_markdown=report,
        sources=all_sources[:25],
        queries_run=queries,
        trace=trace,
        knowledge_id=kid,
    )
