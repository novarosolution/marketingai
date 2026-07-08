#!/usr/bin/env python3
"""Print live Brain Analytics numbers from MongoDB."""

from __future__ import annotations

import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.db import close_db, connect_db, get_client
from app.services.brain.analytics import brain_analytics


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()
    team = await db.teams.find_one({})
    if not team:
        print("No team found.")
        await close_db()
        return

    for rk in ("7d", "30d"):
        data = await brain_analytics(db, team["_id"], range_key=rk)
        s = data["summary"]
        print(f"\n=== Brain Analytics ({rk}) ===")
        print(f"Knowledge entries:     {s['knowledgeEntries']}")
        print(f"Brain answered:        {s['brainPct']}% ({s['brainAnswered']} / {s['totalInteractions']})")
        print(f"Escalated:             {s['escalatedPct']}% ({s['externalEscalated']})")
        print(f"External calls saved:  {s['externalCallsSaved']}")
        print(f"Est. savings:          ₹{s['estimatedSavingsInr']:.2f}")
        print(f"Avg acceptance:        {s['avgAcceptanceRate']}%")
        print(f"Feedback signals:      {s['feedbackCount']}")
        if data["knowledgeGaps"]:
            print("Top knowledge gaps:")
            for g in data["knowledgeGaps"][:5]:
                print(f"  · {g['feature']}: {g['escalations']} escalations ({g['escalationPct']}%)")
        if data["latencyBySource"]:
            print("Latency by source:")
            for r in data["latencyBySource"][:4]:
                print(f"  · {r['source']}: {r['avgLatencyMs']:.0f} ms ({r['count']} calls)")
        if data["byClient"]:
            print("Per client:")
            for c in data["byClient"][:5]:
                print(
                    f"  · {c['clientName']}: {c['interactions']} ix, {c['brainPct']}% brain, ₹{c['estimatedSavingsInr']:.2f}"
                )

    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
