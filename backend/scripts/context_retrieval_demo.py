#!/usr/bin/env python3
"""Before/after demo — smart context retrieval on a client-specific question."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import close_db, connect_db, get_client
from app.services.brain.rag import build_rag_context
from app.services.context_retrieval.assembler import assemble_chat_context
from app.services.memory.context import build_memory_context


def _preview(block: str, max_len: int = 900) -> str:
    block = block.strip()
    if len(block) <= max_len:
        return block or "(empty — weak matches dropped)"
    return block[:max_len] + f"\n… [{len(block) - max_len} chars trimmed]"


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()

    user = await db.users.find_one({"email": "chaudharykuldip453@gmail.com"})
    if not user:
        print("Founder user not found")
        return

    client = await db.clients.find_one({"status": "active"})
    if not client:
        print("No active client")
        return

    client_id = str(client["_id"])
    client_name = client.get("name", "client")
    question = (
        f"For {client_name}: what WhatsApp and compliance rules should we follow "
        "when drafting patient outreach this week?"
    )

    print("=== Context Retrieval — Before vs After ===\n")
    print(f"Client: {client_name}")
    print(f"Q: {question}\n")

    # BEFORE — legacy: dump memory + brain without re-rank/threshold/budget
    mem_old, _ = await build_memory_context(
        db, team_id=user["teamId"], user_id=user["_id"], query=question, client_id=client_id, limit=8
    )
    rag_old, rag_sources_old = await build_rag_context(
        db, team_id=user["teamId"], query=question, client_id=client_id, task_type="chat", limit=6, min_score=0.0
    )
    before = "\n\n".join(x for x in [mem_old, rag_old] if x)
    print("--- BEFORE (legacy dump, min_score=0) ---")
    print(f"Sources: {len(rag_sources_old)} brain + memory block")
    print(_preview(before))
    print(f"\nTotal chars: {len(before)}\n")

    # AFTER — ranked, thresholded, deduped, budget-fit
    assembled = await assemble_chat_context(
        db,
        query=question,
        team_id=user["teamId"],
        user_id=user["_id"],
        client_id=client_id,
    )
    print("--- AFTER (re-ranked + threshold + dedupe + budget) ---")
    for item in assembled.retrieval_items:
        pct = int((item.relevance or 0) * 100)
        print(f"  · [{item.kind}] {item.title} ({pct}% relevant)")
    print()
    print(_preview(assembled.context_block))
    print(f"\nTotal chars: {len(assembled.context_block)}")
    print(f"Tools: {', '.join(assembled.tools_used) or 'none'}")
    print("\nUI: expand 'Context used' on the strategist reply to see these sources.")

    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
