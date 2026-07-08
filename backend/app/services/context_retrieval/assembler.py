"""Assemble tight, deduped retrieval context for chat and reasoning."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai import ContextRetrievalItem, ContextUsedSummary
from app.models.memory import MemoryRecallItem
from app.services.context_retrieval.constants import (
    BRAIN_RELEVANCE_THRESHOLD,
    MAX_ACTIVITY_ITEMS,
    MAX_BRAIN_ITEMS,
    MAX_MEMORY_ITEMS,
    MAX_RETRIEVAL_CHARS,
    MAX_SNIPPET_CHARS,
    MEMORY_RELEVANCE_THRESHOLD,
)
from app.services.context_retrieval.rerank import RankedItem, dedupe_by_text, fit_char_budget, hybrid_relevance
from app.services.memory.search import matches_to_recall_items, retrieve_memories
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

_METRICS_HINTS = re.compile(
    r"\b(ctr|roas|cpl|cpc|leads?|conversions?|spend|revenue|metrics?|performance|analytics)\b",
    re.I,
)


@dataclass
class AssembledContext:
    context_block: str
    memories_used: list[MemoryRecallItem] = field(default_factory=list)
    retrieval_items: list[ContextRetrievalItem] = field(default_factory=list)
    tools_used: list[str] = field(default_factory=list)


async def _ranked_brain_items(
    db: AsyncIOMotorDatabase,
    *,
    query: str,
    team_id,
    client_id: str | None,
    task_type: str | None = "chat",
) -> list[RankedItem]:
    from app.services.brain.search import search_brain

    raw = await search_brain(
        db,
        team_id=team_id,
        query=query,
        client_id=client_id,
        task_type=task_type,
        limit=MAX_BRAIN_ITEMS,
        min_score=BRAIN_RELEVANCE_THRESHOLD,
        rerank=True,
    )
    items: list[RankedItem] = []
    for m in raw:
        src = (m.sources or [{}])[0]
        title = src.get("title") or m.question[:100]
        items.append(
            RankedItem(
                item_id=m.entry_id,
                kind="brain",
                title=title,
                text=m.answer,
                vector_score=m.score,
                relevance=m.score,
                meta={
                    "date": src.get("date", ""),
                    "documentId": src.get("documentId", ""),
                    "kind": m.kind,
                },
            )
        )
    return items


async def _ranked_memory_items(
    db: AsyncIOMotorDatabase,
    *,
    query: str,
    team_id,
    user_id,
    client_id: str | None,
) -> tuple[list[RankedItem], list[Any]]:
    matches = await retrieve_memories(
        db,
        team_id=team_id,
        user_id=user_id,
        query=query,
        client_id=client_id,
        limit=MAX_MEMORY_ITEMS,
        min_score=MEMORY_RELEVANCE_THRESHOLD,
        rerank=True,
    )
    items = [
        RankedItem(
            item_id=m.memory_id,
            kind="memory",
            title=f"Memory ({m.scope})" + (" · pinned" if m.pinned else ""),
            text=m.content,
            vector_score=m.score,
            relevance=m.score,
            meta={"scope": m.scope, "source": m.source, "pinned": m.pinned},
        )
        for m in matches
    ]
    return items, matches


async def _ranked_activity_items(
    db: AsyncIOMotorDatabase,
    *,
    query: str,
    client_id: str,
) -> list[RankedItem]:
    cid = parse_object_id(client_id)
    activities = (
        await db.activities.find({"clientId": cid}).sort("at", -1).limit(20).to_list(20)
    )
    if not activities:
        return []

    ranked: list[RankedItem] = []
    for act in activities:
        title = str(act.get("title") or act.get("type") or "activity")
        body = str(act.get("body") or act.get("title") or "")[:200]
        text = f"{title}: {body}"
        at = act.get("at")
        ts = at.strftime("%Y-%m-%d") if hasattr(at, "strftime") else ""
        rel = hybrid_relevance(query, text, 0.25, recency_boost=0.1)
        if rel < 0.22 and not _tokens_overlap(query, text):
            continue
        ranked.append(
            RankedItem(
                item_id=str(act.get("_id", "")),
                kind="activity",
                title=f"Activity {ts}".strip(),
                text=text,
                vector_score=0.25,
                relevance=rel,
                meta={"date": ts, "type": act.get("type", "")},
            )
        )
    ranked.sort(key=lambda x: x.relevance, reverse=True)
    return ranked[:MAX_ACTIVITY_ITEMS]


def _tokens_overlap(a: str, b: str) -> bool:
    from app.services.context_retrieval.rerank import lexical_overlap

    return lexical_overlap(a, b) >= 0.15


async def _compact_metrics_snippet(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
) -> RankedItem | None:
    try:
        from app.services.context import summarize_client_metrics

        block = await summarize_client_metrics(db, client_id, days=30)
        if not block.strip():
            return None
        return RankedItem(
            item_id=f"metrics:{client_id}",
            kind="metrics",
            title="Performance snapshot (30d)",
            text=block[:900],
            vector_score=0.5,
            relevance=0.55,
            meta={},
        )
    except Exception as exc:
        logger.debug("Metrics snippet skipped: %s", exc)
        return None


def _format_block(items: list[RankedItem]) -> str:
    if not items:
        return ""
    lines = [
        "RETRIEVED CONTEXT (ground answers here; cite source titles — do not invent facts outside this block):"
    ]
    for item in items:
        snippet = item.text[:MAX_SNIPPET_CHARS].strip()
        rel_pct = int(item.relevance * 100)
        lines.append(f"--- [{item.kind.upper()}] {item.title} (relevance {rel_pct}%) ---\n{snippet}")
    return "\n\n".join(lines)


def _to_retrieval_items(items: list[RankedItem]) -> list[ContextRetrievalItem]:
    return [
        ContextRetrievalItem(
            kind=item.kind,
            title=item.title,
            snippet=item.text[:MAX_SNIPPET_CHARS],
            relevance=round(item.relevance, 3),
            sourceId=item.item_id or None,
        )
        for item in items
    ]


def merge_into_context_used(
    base: ContextUsedSummary | None,
    *,
    retrieval_items: list[ContextRetrievalItem],
    recent_activity: list[str] | None = None,
) -> ContextUsedSummary | None:
    if not base and not retrieval_items:
        return None
    ctx = base.model_copy(deep=True) if base else ContextUsedSummary()
    ctx.retrieval_items = retrieval_items
    if recent_activity:
        ctx.recent_activity = recent_activity
    return ctx


async def assemble_chat_context(
    db: AsyncIOMotorDatabase,
    *,
    query: str,
    team_id,
    user_id,
    client_id: str | None,
    task_type: str = "chat",
    include_metrics: bool | None = None,
) -> AssembledContext:
    """
    Gather Brain + memory + client activity, re-rank, dedupe, and fit budget.
    Weak matches below threshold are dropped — never overstuff the prompt.
    """
    pool: list[RankedItem] = []

    brain = await _ranked_brain_items(
        db, query=query, team_id=team_id, client_id=client_id, task_type=task_type
    )
    if brain:
        pool.extend(brain)

    mem, mem_matches = await _ranked_memory_items(
        db, query=query, team_id=team_id, user_id=user_id, client_id=client_id
    )
    if mem:
        pool.extend(mem)

    if client_id:
        activity = await _ranked_activity_items(db, query=query, client_id=client_id)
        pool.extend(activity)

        want_metrics = include_metrics if include_metrics is not None else bool(_METRICS_HINTS.search(query))
        if want_metrics:
            metrics = await _compact_metrics_snippet(db, client_id=client_id)
            if metrics:
                pool.append(metrics)

    if not pool:
        return AssembledContext(context_block="", memories_used=[], retrieval_items=[], tools_used=[])

    deduped = dedupe_by_text(pool)
    selected = fit_char_budget(deduped, MAX_RETRIEVAL_CHARS, per_item_cap=MAX_SNIPPET_CHARS)

    mem_ids = {m.item_id for m in selected if m.kind == "memory"}
    recall = matches_to_recall_items([m for m in mem_matches if m.memory_id in mem_ids])

    tools: list[str] = []
    if any(i.kind == "brain" for i in selected):
        tools.append("search_brain")
    if any(i.kind == "memory" for i in selected):
        tools.append("memory_retrieval")
    if any(i.kind == "activity" for i in selected):
        tools.append("recent_activity")
    if any(i.kind == "metrics" for i in selected):
        tools.append("client_metrics")

    return AssembledContext(
        context_block=_format_block(selected),
        memories_used=recall,
        retrieval_items=_to_retrieval_items(selected),
        tools_used=tools,
    )


async def assemble_legacy_style(
    db: AsyncIOMotorDatabase,
    *,
    query: str,
    team_id,
    user_id,
    client_id: str | None,
) -> tuple[str, list[dict], list[str]]:
    """Drop-in for reasoning pipeline — returns (block, sources, tools)."""
    assembled = await assemble_chat_context(
        db, query=query, team_id=team_id, user_id=user_id, client_id=client_id
    )
    sources = [
        {
            "type": item.kind,
            "title": item.title,
            "snippet": item.snippet[:200],
            "relevance": item.relevance,
            "entryId": item.source_id,
        }
        for item in assembled.retrieval_items
    ]
    return assembled.context_block, sources, assembled.tools_used
