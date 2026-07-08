#!/usr/bin/env python3
"""Live demo: Personal Novaro-only chat — brain answer, unknown, teach & recall."""

from __future__ import annotations

import asyncio
import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.db import close_db, connect_db, get_client
from app.services.novaro_only_chat import run_novaro_only_chat, teach_novaro_brain


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()

    user = await db.users.find_one({"email": "chaudharykuldip453@gmail.com"}) or await db.users.find_one({})
    if not user:
        print("No user in DB.")
        await close_db()
        return

    team_id = user["teamId"]
    user_id = user["_id"]
    print(f"User: {user.get('email')} | Team: {team_id}\n")

    # 1) Meta question — self-knowledge from real data
    print("=" * 60)
    print("SCENARIO 1 — Answer from Novaro Brain (self-knowledge)")
    print("=" * 60)
    q1 = "What do you know?"
    r1 = await run_novaro_only_chat(
        db, team_id=team_id, user_id=user_id, message=q1, feature="personal_chat"
    )
    print(f"Q: {q1}")
    print(f"Badge: {r1.trace.get('recommendedLabel')}")
    print(f"External AI called: {r1.trace.get('externalCall')}")
    print(f"A: {r1.reply[:500]}{'…' if len(r1.reply) > 500 else ''}\n")

    # 2) Unknown question — honest decline
    print("=" * 60)
    print("SCENARIO 2 — Honest unknown (no guessing)")
    print("=" * 60)
    q2 = f"What is the Novaro secret launch code for project {uuid.uuid4().hex[:8]}?"
    r2 = await run_novaro_only_chat(
        db, team_id=team_id, user_id=user_id, message=q2, feature="personal_chat"
    )
    print(f"Q: {q2}")
    print(f"Unknown: {r2.unknown}")
    print(f"Offers: {r2.trace.get('offers')}")
    print(f"External AI called: {r2.trace.get('externalCall')}")
    print(f"A: {r2.reply[:400]}{'…' if len(r2.reply) > 400 else ''}\n")

    # 3) Teach me — save and recall
    print("=" * 60)
    print("SCENARIO 3 — Teach me → saved → recalled next time")
    print("=" * 60)
    q3 = f"What is Novaro's demo favorite coffee order {uuid.uuid4().hex[:6]}?"
    taught = "A flat white with oat milk, no sugar — Kuldip's usual."
    entry_id = await teach_novaro_brain(
        db, team_id=team_id, user_id=user_id, question=q3, answer=taught
    )
    print(f"Taught entry: {entry_id}")
    r3 = await run_novaro_only_chat(
        db, team_id=team_id, user_id=user_id, message=q3, feature="personal_chat"
    )
    print(f"Q: {q3}")
    print(f"Unknown after teach: {r3.unknown}")
    print(f"Confidence: {r3.trace.get('brainConfidence')}")
    print(f"External AI called: {r3.trace.get('externalCall')}")
    print(f"A: {r3.reply[:400]}{'…' if len(r3.reply) > 400 else ''}")

    await close_db()
    print("\nDone — open http://localhost:3000/personal for the UI.")


if __name__ == "__main__":
    asyncio.run(main())
