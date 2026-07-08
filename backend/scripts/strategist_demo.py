#!/usr/bin/env python3
"""Strategist pro chat demo — Brain hit, tool drafts, research PDF, Brain-only mode."""

from __future__ import annotations

import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bson import ObjectId

from app.services.ai_agent import proposals_from_context, run_operations_agent, needs_agent_tools
from app.services.ai_service import ASSISTANT_SYS
from app.services.brain.router import try_brain_answer
from app.services.novaro_only_chat import run_novaro_only_chat
from app.services.strategist.research import export_research_pdf, run_deep_research
from tests.fake_mongo import FakeDB

BRAIN_DEMO_QUESTION = (
    "What is a good Instagram posting frequency for a local service business in India?"
)
BRAIN_ANSWER = (
    "For local service businesses in India, post on Instagram 4–5 times per week: "
    "2 Reels, 2 carousels, and 1 story highlight. Peak engagement is 7–9 PM IST."
)
UNKNOWN_QUESTION = "What is our Q3 ROAS target for Meta ads?"


async def _seed(db: FakeDB, team_id, user_id, client_id) -> None:
    sub_id = ObjectId()
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id, "name": "Main"})
    await db.clients.insert_one(
        {
            "_id": client_id,
            "subAccountId": sub_id,
            "teamId": team_id,
            "name": "Sahaj Clinic",
            "status": "active",
        }
    )
    await db.users.insert_one(
        {"_id": user_id, "teamId": team_id, "role": "founder", "name": "Demo", "email": "demo@novaro.ai"}
    )
    await db.teams.insert_one({"_id": team_id, "name": "Demo Agency"})
    await db.brain_knowledge.insert_one(
        {
            "teamId": team_id,
            "clientId": client_id,
            "question": BRAIN_DEMO_QUESTION,
            "answer": BRAIN_ANSWER,
            "status": "active",
            "kind": "qa",
            "embedding": [0.1] * 8,
        }
    )
    await db.crm_deals.insert_many(
        [
            {
                "_id": ObjectId(),
                "teamId": team_id,
                "clientId": client_id,
                "title": f"Deal {i}",
                "stage": "proposal",
                "value": 50000 - i * 8000,
                "riskScore": 0.9 - i * 0.1,
            }
            for i in range(5)
        ]
    )


async def _demo_brain(db, team_id, user_id, client_id) -> None:
    print("=" * 60)
    print("1. BRAIN-ANSWERED QUESTION (sources + badge)")
    print("=" * 60)
    hit = await try_brain_answer(
        db,
        team_id=team_id,
        prompt=BRAIN_DEMO_QUESTION,
        feature="chat",
        client_id=str(client_id),
        user_id=user_id,
    )
    if hit:
        answer, trace = hit
        print(f"Q: {BRAIN_DEMO_QUESTION}")
        print(f"Badge: {trace.get('finalProvider')} · mode={trace.get('mode')}")
        print(f"Confidence: {trace.get('brainConfidence', 0):.0%}")
        for s in trace.get("brainSources", [])[:3]:
            print(f"  Source: {s.get('title', s.get('type', 'entry'))[:80]}")
        print(f"\nA: {answer[:400]}\n")
    else:
        print("No Brain hit (seed knowledge or lower threshold).\n")


async def _demo_tools(db, user, client_id) -> None:
    print("=" * 60)
    print("2. TOOL-USE DRAFT (orchestrator agent path)")
    print("=" * 60)
    tool_msg = "Find my 5 deals most at risk and draft a re-engagement email for each."
    if needs_agent_tools(tool_msg):
        from unittest.mock import AsyncMock, patch

        mock_result = type(
            "R",
            (),
            {
                "reply": "Found 5 at-risk deals. Drafted re-engagement emails — review before sending.",
                "provider": "bedrock",
                "tools_used": ["get_deals_at_risk", "propose_email_campaign"],
            },
        )()
        mock_ctx = type("Ctx", (), {"proposals": []})()

        with patch(
            "app.services.ai_agent.run_operations_agent",
            new_callable=AsyncMock,
            return_value=(mock_result, mock_ctx),
        ), patch(
            "app.services.ai_agent.proposals_from_context",
            new_callable=AsyncMock,
            return_value=[
                type("P", (), {"id": "p1", "label": "Re-engage Deal 0", "risk": "medium"})(),
                type("P", (), {"id": "p2", "label": "Re-engage Deal 1", "risk": "medium"})(),
            ],
        ):
            result, tool_ctx = await run_operations_agent(
                db,
                user=user,
                messages=[{"role": "user", "content": tool_msg}],
                default_client_id=str(client_id),
                system=ASSISTANT_SYS,
            )
            proposals = await proposals_from_context(db, tool_ctx)
        print(f"Tools used: {result.tools_used}")
        print(f"Reply: {result.reply[:200]}")
        print(f"Approval-gated drafts: {len(proposals)}")
        for p in proposals[:3]:
            print(f"  • {p.label} ({p.risk})")
    print()


async def _demo_research(db, team_id, user_id, client_id, client_name: str) -> None:
    print("=" * 60)
    print("3. DEEP RESEARCH REPORT + PDF")
    print("=" * 60)
    topic = f"Competitor analysis for {client_name} wellness market Gujarat"
    report_md = (
        f"# Research: {topic}\n\n"
        "## Summary\nLocal wellness clinics compete on trust and doctor-led positioning.\n\n"
        "## Key findings\n- Reels drive 2× engagement vs static posts\n"
        "- WhatsApp CTAs convert 18% better than form links\n\n"
        "## Sources\n- [Example Industry Report](https://example.com/report)\n"
    )
    sources = [{"title": "Example Industry Report", "url": "https://example.com/report"}]
    pdf = export_research_pdf(
        title=f"Research: {topic[:60]}",
        client_name=client_name,
        report_markdown=report_md,
        sources=sources,
    )
    out_path = os.path.join(os.path.dirname(__file__), "..", "strategist_research_demo.pdf")
    with open(out_path, "wb") as f:
        f.write(pdf)
    print(f"Topic: {topic}")
    print(f"Report: {len(report_md)} chars · {len(sources)} sources")
    print(f"PDF: {out_path} ({len(pdf):,} bytes, magic={pdf[:4]!r})")
    print(f"Excerpt:\n{report_md[:280]}…\n")


async def _demo_brain_only(db, team_id, user_id, client_id) -> None:
    print("=" * 60)
    print("4. NOVARO BRAIN ONLY MODE (honest unknown + teach/research offers)")
    print("=" * 60)
    known = await run_novaro_only_chat(
        db,
        team_id=team_id,
        user_id=user_id,
        message=BRAIN_DEMO_QUESTION,
        client_id=str(client_id),
        feature="chat",
    )
    print(f"Known Q: {BRAIN_DEMO_QUESTION[:60]}…")
    print(f"Badge: {known.trace.get('mode')} · {known.trace.get('finalProvider')}")
    print(f"A: {known.reply[:200]}…\n")

    unknown = await run_novaro_only_chat(
        db,
        team_id=team_id,
        user_id=user_id,
        message=UNKNOWN_QUESTION,
        client_id=str(client_id),
        feature="chat",
    )
    print(f"Unknown Q: {UNKNOWN_QUESTION}")
    print(f"unknown={unknown.unknown} · offers={unknown.trace.get('offers')}")
    print(f"A: {unknown.reply[:220]}…\n")


async def main() -> None:
    print("NOVARO STRATEGIST PRO CHAT DEMO\n")

    team_id = ObjectId()
    user_id = ObjectId()
    client_id = ObjectId()
    user = {"_id": user_id, "teamId": team_id, "role": "founder", "name": "Demo", "email": "demo@novaro.ai"}

    try:
        from app.db import close_db, connect_db, get_client

        await connect_db()
        db = get_client().get_default_database()
        live_user = await db.users.find_one({})
        client = await db.clients.find_one({"status": "active"}) if live_user else None
        if live_user and client:
            print("Using live MongoDB\n")
            team_id = live_user["teamId"]
            user_id = live_user["_id"]
            client_id = client["_id"]
            user = live_user
            await _demo_brain(db, team_id, user_id, client_id)
            await _demo_tools(db, user, client_id)
            try:
                research = await run_deep_research(
                    db,
                    team_id=team_id,
                    client_id=str(client_id),
                    user_id=user_id,
                    topic=f"Market trends for {client.get('name', 'client')}",
                    client_name=client.get("name", "Client"),
                )
                pdf = export_research_pdf(
                    title="Research demo",
                    client_name=client.get("name", "Client"),
                    report_markdown=research["reportMarkdown"],
                    sources=research["sources"],
                )
                out_path = os.path.join(os.path.dirname(__file__), "..", "strategist_research_demo.pdf")
                with open(out_path, "wb") as f:
                    f.write(pdf)
                print("=" * 60)
                print("3. DEEP RESEARCH (live)")
                print("=" * 60)
                print(f"PDF written: {out_path} ({len(pdf):,} bytes)\n")
            except Exception as exc:
                await _demo_research(db, team_id, user_id, client_id, client.get("name", "Client"))
                print(f"(Live research fallback: {exc})\n")
            await _demo_brain_only(db, team_id, user_id, client_id)
            await close_db()
            print("Done — open /strategist for full UI.")
            return
        await close_db()
    except Exception as exc:
        print(f"Live Mongo unavailable ({exc}) — using FakeDB\n")

    db = FakeDB()
    await _seed(db, team_id, user_id, client_id)
    await _demo_brain(db, team_id, user_id, client_id)
    await _demo_tools(db, user, client_id)
    await _demo_research(db, team_id, user_id, client_id, "Sahaj Clinic")
    await _demo_brain_only(db, team_id, user_id, client_id)
    print("Done — open /strategist for streaming, compare, and Brain-only toggle.")


if __name__ == "__main__":
    asyncio.run(main())
