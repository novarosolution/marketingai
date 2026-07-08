"""RAG context retrieval from ingested Brain documents."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.brain.search import search_brain
from app.services.context_retrieval.constants import (
    BRAIN_RELEVANCE_THRESHOLD,
    MAX_SNIPPET_CHARS,
)


async def build_rag_context(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    query: str,
    client_id: str | None = None,
    task_type: str | None = None,
    limit: int = 4,
    min_score: float | None = None,
) -> tuple[str, list[dict]]:
    """Return formatted context block + citation sources for AI prompts."""
    threshold = BRAIN_RELEVANCE_THRESHOLD if min_score is None else min_score
    matches = await search_brain(
        db,
        team_id=team_id,
        query=query,
        client_id=client_id,
        task_type=task_type,
        limit=limit,
        min_score=threshold,
        rerank=True,
    )
    if not matches:
        return "", []

    lines = [
        "RETRIEVED AGENCY KNOWLEDGE (ground answers in these excerpts; cite source titles):"
    ]
    sources: list[dict] = []
    seen: set[str] = set()

    for m in matches:
        src = (m.sources or [{}])[0]
        title = src.get("title") or m.question[:100]
        date_label = src.get("date", "")
        cite_key = f"{title}:{m.entry_id}"
        if cite_key in seen:
            continue
        seen.add(cite_key)
        header = f"--- Source: {title}"
        if date_label:
            header += f" ({date_label})"
        header += " ---"
        lines.append(f"{header}\n{m.answer[:MAX_SNIPPET_CHARS]}")
        sources.append(
            {
                "type": "document",
                "entryId": m.entry_id,
                "title": title,
                "date": date_label,
                "documentId": src.get("documentId", ""),
                "relevance": round(m.score, 3),
            }
        )

    return "\n\n".join(lines), sources
