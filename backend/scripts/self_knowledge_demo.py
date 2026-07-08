#!/usr/bin/env python3
"""Demo — Novaro AI self-knowledge: 5 meta-questions + honest capability decline."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bson import ObjectId

from app.services.self_knowledge.answers import build_self_knowledge_answer
from tests.fake_mongo import FakeDB


async def _seed(db, team_id, user_id, client_id) -> None:
    sub_id = ObjectId()
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id, "name": "Main"})
    await db.clients.insert_one(
        {
            "_id": client_id,
            "subAccountId": sub_id,
            "name": "Sahaj Clinic",
            "status": "active",
            "industry": "Healthcare",
        }
    )
    await db.brand_kits.insert_one({"clientId": client_id, "voice": "Warm, trustworthy clinical tone"})
    await db.ai_memories.insert_one(
        {
            "teamId": team_id,
            "clientId": client_id,
            "scope": "client",
            "status": "active",
            "content": "Prefers WhatsApp CTAs on social posts",
            "importance": 0.85,
            "source": "chat",
        }
    )
    await db.brain_knowledge.insert_one(
        {
            "teamId": team_id,
            "clientId": client_id,
            "question": "Best posting time for Sahaj?",
            "answer": "7–9 PM IST for Reels",
            "status": "active",
            "kind": "qa",
            "taskType": "social",
        }
    )
    await db.brain_interactions.insert_one(
        {"teamId": team_id, "route": "brain", "externalCall": False, "feature": "chat", "userAction": "none"}
    )


async def run_demo(db, user: dict, client_id: str | None) -> None:
    questions = [
        ("What can you do?", None),
        ("What have you learned?", None),
        ("What do you know about Sahaj Clinic?", client_id),
        ("What are you unsure about?", None),
        ("How do I make you smarter?", None),
        ("Can you make phone calls automatically?", None),
    ]

    print("=" * 60)
    print("NOVARO AI SELF-KNOWLEDGE DEMO")
    print("=" * 60)
    print("Registry auto-derived from TOOL_SPECS + FEATURE_REGISTRY + providers\n")

    for q, cid in questions:
        result = await build_self_knowledge_answer(db, user=user, message=q, client_id=cid)
        print(f"Q: {q}")
        print("-" * 60)
        # First ~900 chars — enough to see honest answer without wall of text
        preview = result["reply"][:900]
        if len(result["reply"]) > 900:
            preview += "…"
        print(preview)
        print(f"\n[kind={result['queryKind']} · tools={', '.join(result['toolsUsed'])}]\n")

    print("Done — self-knowledge demo complete.")


async def main() -> None:
    team_id = ObjectId()
    user_id = ObjectId()
    client_id = ObjectId()
    user = {
        "_id": user_id,
        "teamId": team_id,
        "role": "founder",
        "name": "Demo Founder",
        "email": "demo@novaro.ai",
    }

    try:
        from app.db import close_db, connect_db, get_client

        await connect_db()
        db = get_client().get_default_database()
        live_user = await db.users.find_one({})
        client = await db.clients.find_one({"status": "active"}) if live_user else None
        if live_user and client:
            print("Using live MongoDB\n")
            await run_demo(db, live_user, str(client["_id"]))
            await close_db()
            return
        await close_db()
    except Exception as exc:
        print(f"Live Mongo unavailable ({exc}) — using FakeDB\n")

    db = FakeDB()
    await _seed(db, team_id, user_id, client_id)
    await run_demo(db, user, str(client_id))


if __name__ == "__main__":
    asyncio.run(main())
