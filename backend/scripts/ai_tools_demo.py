#!/usr/bin/env python3
"""
Multi-tool demo: at-risk deals → re-engagement email drafts (approval-gated).
Works offline (FakeDB). Tries live MongoDB when available.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bson import ObjectId

from app.services.ai_tool_runner import invoke_tool
from app.services.ai_tools import ToolContext
from tests.fake_mongo import FakeDB


async def _seed(db, team_id, sub_id, client_id, name: str) -> None:
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id, "name": "Main"})
    await db.clients.insert_one(
        {"_id": client_id, "subAccountId": sub_id, "name": name, "status": "active"}
    )
    today = date.today()
    titles = [
        "Annual wellness package",
        "Corporate health screening",
        "Follow-up consultation bundle",
        "Family care plan renewal",
        "Executive health checkup",
    ]
    for i, title in enumerate(titles):
        await db.deals.insert_one(
            {
                "clientId": client_id,
                "title": title,
                "value": 95000 - i * 12000,
                "stage": "proposal" if i % 2 == 0 else "qualified",
                "probability": 22 + i * 3,
                "expectedClose": today - timedelta(days=i + 1),
                "status": "open",
            }
        )


async def run_demo(db, user_doc, client_id: str, client_name: str) -> None:
    ctx = ToolContext(db=db, user=user_doc, default_client_id=client_id)
    query = "Find my 5 at-risk deals and draft a re-engagement email for each"

    print("=" * 60)
    print("USER REQUEST")
    print("=" * 60)
    print(f'"{query}"\n')

    print("=" * 60)
    print("TOOL 1 — get_deals_at_risk (read CRM)")
    print("=" * 60)
    risk = json.loads(
        await invoke_tool("get_deals_at_risk", {"clientId": client_id, "limit": 5}, ctx)
    )
    deals = risk.get("atRiskDeals", [])
    print(f"Found {len(deals)} at-risk deal(s):")
    for d in deals:
        print(f"  · {d['title']} (risk {d['riskScore']}) — {', '.join(d['reasons'])}")

    print("\n" + "=" * 60)
    print("TOOL 2 — get_brand_profile (read brand context for drafts)")
    print("=" * 60)
    brand = json.loads(await invoke_tool("get_brand_profile", {"clientId": client_id}, ctx))
    tone = (brand.get("brandContextText") or brand.get("voice") or "professional, warm")[:100]
    print(f"Brand tone hint: {tone}…")

    print("\n" + "=" * 60)
    print(f"TOOL 3 — propose_email_campaign x{len(deals)} (approval-gated drafts)")
    print("=" * 60)
    for d in deals:
        subject = f"Re: {d['title']} — quick check-in"
        body = (
            f"<p>Hi,</p><p>Following up on <strong>{d['title']}</strong>. "
            f"We'd love to help move this forward.</p><p>— Novaro team</p>"
        )
        prop = json.loads(
            await invoke_tool(
                "propose_email_campaign",
                {
                    "clientId": client_id,
                    "subject": subject,
                    "bodyHtml": body,
                    "label": f"Re-engage: {d['title'][:40]}",
                    "dealId": d.get("dealId"),
                },
                ctx,
            )
        )
        print(f"  ✓ Proposal {prop.get('proposalId')[:8]}… — {prop.get('status')} — NOT sent")

    tools_used = ["get_deals_at_risk", "get_brand_profile"] + ["propose_email_campaign"] * len(deals)
    logs = [v for v in db.audit_logs.docs.values() if v.get("resource") == "ai_tool_call"]

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Tools used: {', '.join(dict.fromkeys(tools_used))}")
    print(f"Tool calls audited: {len(logs)} (all ok: {all(l.get('meta', {}).get('ok') for l in logs)})")
    print(f"Pending proposals: {len(ctx.proposal_ids)} — await approval in AI Proposals")
    print("Nothing was sent, invoiced, or spent automatically.")
    print("\nDone — multi-tool demo complete.")


async def main() -> None:
    team_id = ObjectId()
    sub_id = ObjectId()
    client_id = ObjectId()
    user_id = ObjectId()
    user_doc = {
        "_id": user_id,
        "teamId": team_id,
        "role": "manager",
        "name": "Demo User",
        "email": "demo@novaro.ai",
    }

    try:
        from app.db import close_db, connect_db, get_client

        await connect_db()
        db = get_client().get_default_database()
        team = await db.teams.find_one({})
        user = await db.users.find_one({}) if team else None
        client = await db.clients.find_one({}) if team else None
        if team and user and client:
            print("Using live MongoDB\n")
            user_doc = {
                "_id": user["_id"],
                "teamId": team["_id"],
                "role": user.get("role", "manager"),
                "name": user.get("name", ""),
                "email": user.get("email", ""),
            }
            cid = str(client["_id"])
            open_count = await db.deals.count_documents({"clientId": client["_id"], "status": "open"})
            if open_count < 5:
                sub = await db.sub_accounts.find_one({"teamId": team["_id"]})
                if sub:
                    await _seed(db, team["_id"], sub["_id"], client["_id"], client.get("name", "Client"))
            await run_demo(db, user_doc, cid, client.get("name", "Client"))
            await close_db()
            return
        await close_db()
    except Exception as exc:
        print(f"Live Mongo unavailable ({exc}) — using FakeDB\n")

    db = FakeDB()
    await _seed(db, team_id, sub_id, client_id, "Sahaj Clinic")
    await run_demo(db, user_doc, str(client_id), "Sahaj Clinic")


if __name__ == "__main__":
    asyncio.run(main())
