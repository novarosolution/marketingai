#!/usr/bin/env python3
"""Ingest one document and show it retrieved + cited in a Brain answer."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.config import settings
from app.db import close_db, connect_db, get_client
from app.services.brain.ingestion import ingest_pasted_text
from app.services.brain.rag import build_rag_context
from app.services.brain.router import try_brain_answer
from app.services.brain.search import search_brain


async def main() -> None:
    settings.brain_enabled = True
    settings.brain_confidence_threshold = 0.35

    await connect_db()
    db = get_client().get_default_database()

    team = await db.teams.find_one({})
    if not team:
        print("No team in DB.")
        await close_db()
        return

    team_id = team["_id"]
    token = "NOVARO-LIVE-DOC-8821"
    doc_text = f"""
Novaro Agency Playbook ({token})

WhatsApp re-engagement for Gujarat SMB clinics:
- Send a personal check-in within 48 hours of missed appointment
- Offer a ₹500 consultation credit (valid 14 days)
- Always include clinic name and DPDP opt-out line
- Best send window: Tue–Thu 10am–12pm IST
"""

    print("--- Ingest document ---")
    result = await ingest_pasted_text(
        db,
        team_id=team_id,
        text=doc_text.strip(),
        title="Novaro Agency Playbook",
        scope="global",
        document_date="2026-03-15",
    )
    print(f"Document: {result.get('filename')} | chunks: {result.get('chunkCount')} | deduped: {result.get('deduplicated')}")

    query = f"What WhatsApp re-engagement steps for clinics? Reference {token}"

    print("\n--- Semantic search ---")
    matches = await search_brain(db, team_id=team_id, query=query, limit=2, min_score=0.0)
    for m in matches[:2]:
        src = (m.sources or [{}])[0]
        print(f"  score={m.score:.3f} source={src.get('title')} date={src.get('date')}")
        print(f"  excerpt: {m.answer[:120]}…")

    print("\n--- RAG context (for AI features) ---")
    rag, sources = await build_rag_context(db, team_id=team_id, query=query)
    print(rag[:400] + "…")
    print(f"Sources: {[s.get('title') for s in sources]}")

    print("\n--- Brain direct answer (with citation trace) ---")
    hit = await try_brain_answer(db, team_id=team_id, prompt=query, feature="social")
    if hit:
        text, trace = hit
        print(f"Answer: {text[:300]}…")
        print(f"Citations: {trace.get('brainSources')}")
    else:
        print("No direct Brain hit (threshold); RAG still available for cascade.")

    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
