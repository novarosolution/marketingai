#!/usr/bin/env python3
"""Live Brain admin demo — list entries, edit one, verify improved answer."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.db import close_db, connect_db, get_client
from app.services.brain.admin import edit_entry, query_knowledge
from app.services.brain.router import try_brain_answer


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()
    team = await db.teams.find_one({})
    if not team:
        print("No team found")
        await close_db()
        return

    team_id = team["_id"]
    print(f"=== Brain admin live demo — team {team_id} ===\n")

    result = await query_knowledge(db, team_id=team_id, page_size=10, sort="-recency")
    items = result["items"]
    print(f"Knowledge library: {result['total']} entries (showing {len(items)})\n")
    for i, row in enumerate(items[:8], 1):
        print(
            f"  {i}. [{row['kindLabel']}] {row['question'][:70]}… "
            f"| quality={row['qualityLabel']} | reuse={row['reuseCount']}"
        )

    if not items:
        print("No entries to edit.")
        await close_db()
        return

    target = items[0]
    entry_id = target["_id"]
    question = target["question"]
    print(f"\n--- Editing entry {entry_id} ---")
    print(f"Question: {question}")

    improved = (
        "VERIFIED ADMIN EDIT: Post 5 Reels/week + 3 static posts for local India businesses. "
        "Best times 7–9 AM and 7–10 PM IST. Always include WhatsApp CTA."
    )
    detail = await edit_entry(
        db,
        team_id=team_id,
        entry_id=entry_id,
        user_id=None,
        answer=improved,
        note="Admin screen live verification edit",
    )
    print(f"Saved verified edit. Quality={detail.get('quality')} rating={detail.get('rating')}")

    print("\n--- Testing Brain retrieval after edit ---")
    hit = await try_brain_answer(db, team_id=team_id, prompt=question, feature="social")
    if hit:
        text, trace = hit
        print(f"Route: {trace.get('mode')} | confidence={trace.get('brainConfidence', 0):.2f}")
        print(f"Answer contains 'VERIFIED ADMIN EDIT': {'VERIFIED ADMIN EDIT' in text}")
        print(f"Preview: {text[:180]}…")
    else:
        print("No brain hit (check threshold or feature allowlist)")

    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
