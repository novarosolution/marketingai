#!/usr/bin/env python3
"""Live command center demo — populated queue + one approval action."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.db import close_db, connect_db, get_client
from app.services.command_center.service import get_command_center


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()

    user = await db.users.find_one({"email": "chaudharykuldip453@gmail.com"}) or await db.users.find_one({})
    if not user:
        print("No user in DB.")
        await close_db()
        return

    print("=== Command Center (live) ===\n")
    cc = await get_command_center(db, user=user, refresh_briefing=True)

    print(f"Greeting: {cc.briefing.greeting}")
    print(f"Summary: {cc.briefing.summary}\n")
    print(f"Wins ({len(cc.briefing.wins)}):")
    for w in cc.briefing.wins[:3]:
        print(f"  • {w}")
    print(f"\nAttention queue ({len(cc.attention)} items):")
    for item in cc.attention[:8]:
        print(f"  [{item.priority}] {item.client_name} — {item.title} ({item.kind}) → {item.action_label}")

    print(f"\nKPIs: {', '.join(f'{k.label}={k.value}' for k in cc.kpis)}")
    print(f"Client health: {len(cc.client_health)} clients")
    print(f"Suggestions: {len(cc.suggestions)}")

    # Take one approval action if available
    proposal_item = next((i for i in cc.attention if i.kind == "proposal" and i.proposal_id), None)
    if proposal_item:
        from app.routers.command_center import attention_action
        from app.models.command_center import AttentionActionRequest

        print(f"\n=== Action: approve proposal {proposal_item.proposal_id} ===")
        result = await attention_action(
            proposal_item.id,
            AttentionActionRequest(action="approve", proposalId=proposal_item.proposal_id),
            user=user,
            db=db,
        )
        print(f"Result: {result}")
    else:
        print("\n(No pending proposals in queue — approve action skipped)")

    print("\nOpen http://localhost:3000/ for the full command center UI.")
    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
