#!/usr/bin/env python3
"""
Memory demo — chat 1 captures a fact; chat 2 (separate session) recalls it.
Works offline (FakeDB). Tries live MongoDB when available.
"""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bson import ObjectId

from app.services.context_retrieval.assembler import assemble_chat_context
from app.services.memory.capture import parse_remember_intent, save_explicit_memory
from app.services.memory.search import retrieve_memories
from app.services.memory.store import create_memory
from tests.fake_mongo import FakeDB


async def run_demo(db, team_id, user_id, client_id: str, client_name: str) -> None:
    print("=" * 60)
    print("CHAT 1 — Capture durable fact (simulated post-chat + explicit remember)")
    print("=" * 60)

    # Simulates auto-capture from a strategist turn
    fact = f"Priya prefers short, punchy captions — never more than 2 lines for {client_name}"
    mid = await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content=fact,
        scope="user",
        source="chat",
        importance=0.85,
        pinned=True,
        conversation_id=str(ObjectId()),
    )
    print(f"Auto-captured (chat 1): {fact}")
    print(f"Memory id: {mid}")

    explicit = f"Remember that {client_name} audience is 25-45 women in Ahmedabad"
    parsed = parse_remember_intent(explicit)
    eid = await save_explicit_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content=parsed or "",
        client_id=client_id,
        conversation_id=str(ObjectId()),
    )
    print(f"Explicit remember: {parsed}")
    print(f"Client memory id: {eid}\n")

    print("=" * 60)
    print("CHAT 2 — Separate conversation recalls memories into context")
    print("=" * 60)
    query = f"Write a Reels caption for {client_name} wellness post"
    assembled = await assemble_chat_context(
        db,
        query=query,
        team_id=team_id,
        user_id=user_id,
        client_id=client_id,
    )

    print(f"Query: {query}")
    print(f"Using memory: {len(assembled.memories_used)} recalled")
    for m in assembled.memories_used:
        print(f"  • [{m.scope}] {m.content[:90]}")

    has_user_pref = any("punchy captions" in m.content for m in assembled.memories_used)
    has_client_fact = any("Ahmedabad" in m.content for m in assembled.memories_used)
    print(f"\nUser preference recalled: {has_user_pref}")
    print(f"Client fact recalled: {has_client_fact}")
    print(f"Context block includes memory: {'LONG-TERM MEMORY' in assembled.context_block}")

    print("\n" + "=" * 60)
    print("ISOLATION — different client must not see Sahaj facts")
    print("=" * 60)
    other_client = str(ObjectId())
    isolated = await retrieve_memories(
        db,
        team_id=team_id,
        user_id=user_id,
        query="audience women Ahmedabad",
        client_id=other_client,
        limit=5,
        min_score=0.05,
    )
    leak = any("Ahmedabad" in m.content for m in isolated)
    print(f"Cross-client leak: {leak} (expected False)")

    print("\nDone — open /memory or Strategist to see 'Using memory' indicator live.")


async def main() -> None:
    team_id = ObjectId()
    user_id = ObjectId()
    client_id = str(ObjectId())
    client_name = "Sahaj Clinic"

    try:
        from app.db import close_db, connect_db, get_client

        await connect_db()
        db = get_client().get_default_database()
        team = await db.teams.find_one({})
        user = await db.users.find_one({})
        client = await db.clients.find_one({})
        if team and user and client:
            print("Using live MongoDB\n")
            await run_demo(db, team["_id"], user["_id"], str(client["_id"]), client.get("name", client_name))
            await close_db()
            return
        await close_db()
    except Exception as exc:
        print(f"Live Mongo unavailable ({exc}) — using FakeDB\n")

    db = FakeDB()
    await run_demo(db, team_id, user_id, client_id, client_name)


if __name__ == "__main__":
    asyncio.run(main())
