#!/usr/bin/env python3
"""Live AI feedback demo — edit an answer, confirm Brain serves the corrected version."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.config import settings
from app.db import close_db, connect_db, get_client
from app.services.brain.interactions import apply_feedback, log_interaction
from app.services.brain.router import try_brain_answer
from app.services.brain.search import search_brain


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()

    team = await db.teams.find_one({})
    if not team:
        print("No team found — log in first.")
        await close_db()
        return

    team_id = team["_id"]
    print(f"Team: {team_id}")
    print(f"Brain enabled: {settings.brain_enabled}\n")

    question = "What Instagram posting frequency works for a local gym in India?"
    original = "Post 2 times per week on Instagram for gyms."
    corrected = (
        "Post 4–5 Reels per week plus 2–3 static posts for local gyms in India. "
        "This is the user-corrected preferred answer from inline feedback."
    )

    print("--- Step 1: Simulate AI answer + inline edit feedback ---")
    iid = await log_interaction(
        db,
        team_id=team_id,
        feature="social",
        prompt=question,
        response=original,
        route="premium",
        provider="groq",
        model="llama",
    )
    print(f"Interaction logged: {iid}")
    print(f"Original: {original}")

    fb = await apply_feedback(
        db,
        interaction_id=iid,
        action="edited",
        edited_response=corrected,
    )
    print(f"Feedback applied — knowledgeId: {fb.get('knowledgeId')}")
    print(f"Corrected: {corrected[:120]}...")

    print("\n--- Step 2: Same question — Brain serves corrected answer ---")
    hit = await try_brain_answer(
        db,
        team_id=team_id,
        prompt=question,
        feature="social",
    )
    if hit:
        text, trace = hit
        print(f"Route: {trace.get('mode')} | Confidence: {trace.get('brainConfidence', 0):.2f}")
        print(f"Knowledge id: {trace.get('brainKnowledgeId')}")
        if "4–5 Reels" in text or "4-5 Reels" in text:
            print("SUCCESS: Brain returned the user-corrected preferred answer.")
        else:
            print(f"Answer preview: {text[:200]}...")
    else:
        print("No brain hit on exact question — check embeddings / threshold.")

    similar = "How often should a local gym post on Instagram in India?"
    print(f"\n--- Step 3: Similar question — '{similar}' ---")
    matches = await search_brain(
        db, team_id=team_id, query=similar, task_type="social", limit=3, min_score=0.0
    )
    if matches:
        top = matches[0]
        print(f"Top match score: {top.score:.3f} | entry: {top.entry_id}")
        print(f"Stored answer preview: {top.answer[:120]}...")
        if fb.get("knowledgeId") == top.entry_id:
            print("SUCCESS: Corrected entry ranks first for similar phrasing.")
    else:
        print("No semantic matches found.")

    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
