#!/usr/bin/env python3
"""Demo: orchestrator paths — recall, search+reason, tools, image."""

from __future__ import annotations

import asyncio
import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.db import close_db, connect_db, get_client
from app.services.brain.knowledge import store_knowledge
from app.services.orchestrator.pipeline import run_orchestrator


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()

    user = await db.users.find_one({"email": "chaudharykuldip453@gmail.com"}) or await db.users.find_one({})
    client = await db.clients.find_one({}) if user else None
    if not user:
        print("No user in DB.")
        await close_db()
        return

    user_doc = {
        "_id": user["_id"],
        "teamId": user["teamId"],
        "role": user.get("role", "manager"),
        "email": user.get("email", ""),
    }
    client_id = str(client["_id"]) if client else None
    system = "You are Novaro AI, a marketing strategist."

    print(f"User: {user_doc['email']} | Client: {client.get('name') if client else 'none'}\n")

    # --- 1. RECALL ---
    q1 = f"What is Novaro orchestrator demo policy {uuid.uuid4().hex[:6]}?"
    a1 = "Orchestrator demo policy: always cite Brain sources when recalling."
    await store_knowledge(
        db,
        team_id=user["teamId"],
        question=q1,
        answer=a1,
        kind="qa",
        task_type="chat",
        quality="accepted",
    )
    r1 = await run_orchestrator(db, user=user_doc, message=q1, system=system, client_id=client_id)
    print("=" * 60)
    print("PATH 1 — RECALL (Brain hit, no external AI)")
    print("=" * 60)
    print(f"Q: {q1}")
    print(f"Path: {r1.trace.get('orchestratorPath')}")
    print(f"External AI: {r1.trace.get('externalCall')}")
    print(f"A: {r1.reply[:300]}\n")

    # --- 2. SEARCH + REASON ---
    q2 = "What are the latest social media marketing trends in 2025?"
    r2 = await run_orchestrator(db, user=user_doc, message=q2, system=system, client_id=client_id)
    print("=" * 60)
    print("PATH 2 — SEARCH + REASON (web gather + compose)")
    print("=" * 60)
    print(f"Q: {q2}")
    print(f"Path: {r2.trace.get('orchestratorPath')}")
    print(f"Intent: {r2.trace.get('intent')}")
    print(f"Web used: {r2.trace.get('webResearchUsed')}")
    print(f"Provider: {r2.trace.get('finalProvider')}")
    print(f"A: {r2.reply[:400]}{'…' if len(r2.reply) > 400 else ''}\n")

    # --- 3. TOOLS ---
    q3 = "Show me deals at risk for this client"
    r3 = await run_orchestrator(
        db,
        user=user_doc,
        message=q3,
        system=system,
        client_id=client_id,
        history=[{"role": "user", "content": q3}],
    )
    print("=" * 60)
    print("PATH 3 — TOOL USE (CRM / data)")
    print("=" * 60)
    print(f"Q: {q3}")
    print(f"Path: {r3.trace.get('orchestratorPath')}")
    print(f"Tools: {r3.tools_used}")
    print(f"A: {r3.reply[:400]}{'…' if len(r3.reply) > 400 else ''}\n")

    # --- 4. IMAGE ---
    q4 = "Generate an image for a minimalist tech startup hero banner"
    r4 = await run_orchestrator(
        db,
        user=user_doc,
        message=q4,
        system=system,
        client_id=client_id,
    )
    print("=" * 60)
    print("PATH 4 — IMAGE GENERATION")
    print("=" * 60)
    print(f"Q: {q4}")
    print(f"Path: {r4.trace.get('orchestratorPath')}")
    print(f"Provider: {r4.trace.get('finalProvider')}")
    print(f"A: {r4.reply[:500]}{'…' if len(r4.reply) > 500 else ''}")

    await close_db()
    print("\nDone — open Strategist chat to see the path expander on each reply.")


if __name__ == "__main__":
    asyncio.run(main())
