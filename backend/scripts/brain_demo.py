#!/usr/bin/env python3
"""
Novaro Brain demo — brain hit + teach & recall + ROI stats.
Works offline (FakeDB). Tries live MongoDB when available.
"""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bson import ObjectId

from app.config import settings
from app.services.brain.analytics import SAVINGS_INR_PER_BRAIN_HIT, brain_analytics
from app.services.brain.interactions import brain_stats
from app.services.brain.knowledge import store_knowledge
from app.services.brain.router import try_brain_answer
from app.services.novaro_only_chat import run_novaro_only_chat, teach_novaro_brain
from tests.fake_mongo import FakeDB


async def run_demo(db, team_id, user_id) -> None:
    print(f"Brain enabled: {settings.brain_enabled} · threshold: {settings.brain_confidence_threshold}")
    print(f"Embeddings: {'Gemini' if settings.gemini_api_key else 'local cosine (dev fallback)'}\n")

    # --- DEMO 1: Brain answers from stored knowledge ---
    print("=" * 60)
    print("DEMO 1 — Brain answers FIRST (stored knowledge)")
    print("=" * 60)
    seed_q = "What is a good Instagram posting frequency for a local service business in India?"
    seed_a = (
        "Post 4–5 Reels per week plus 2–3 static posts. "
        "Best times: 7–9 AM and 7–9 PM IST for Gujarat SMB audiences."
    )
    kid = await store_knowledge(
        db,
        team_id=team_id,
        question=seed_q,
        answer=seed_a,
        kind="marketing",
        quality="accepted",
        task_type="social",
        verified=True,
    )
    print(f"Stored entry: {kid}")

    hit = await try_brain_answer(
        db,
        team_id=team_id,
        prompt=seed_q,
        feature="social",
        user_id=user_id,
    )
    if not hit:
        print("FAIL: expected brain hit")
        return
    text, trace = hit
    print(f"Route: {trace.get('mode')} · Provider: {trace.get('finalProvider')}")
    print(f"Confidence: {trace.get('brainConfidence', 0):.2f} · External call: {trace.get('externalCall')}")
    print(f"A: {text[:220]}…")

    # --- DEMO 2: Teach me → recall later ---
    print("\n" + "=" * 60)
    print("DEMO 2 — Teach me → recalled on next ask")
    print("=" * 60)
    teach_q = "What is Novaro's preferred email send time for B2B clients?"
    teach_a = "Tuesday and Thursday at 10:00 AM IST — highest open rates for B2B in India."

    entry_id = await teach_novaro_brain(
        db,
        team_id=team_id,
        user_id=user_id,
        question=teach_q,
        answer=teach_a,
    )
    print(f"Taught entry: {entry_id}")

    recall = await run_novaro_only_chat(
        db,
        team_id=team_id,
        user_id=user_id,
        message=teach_q,
        feature="personal_chat",
    )
    print(f"Recalled: unknown={recall.unknown} · externalCall={recall.trace.get('externalCall')}")
    print(f"Confidence: {recall.trace.get('brainConfidence', 0):.2f}")
    print(f"A: {recall.reply[:220]}")

    if recall.unknown or teach_a not in recall.reply:
        # Exact-match path should always work
        hit2 = await try_brain_answer(
            db, team_id=team_id, prompt=teach_q, feature="personal_chat", user_id=user_id
        )
        if hit2:
            print(f"(Fallback brain hit) A: {hit2[0][:220]}")
        else:
            print("WARN: teach recall below threshold — exact match should still hit")

    # --- Stats ---
    print("\n" + "=" * 60)
    print("BRAIN ROI & GAPS")
    print("=" * 60)
    stats = await brain_stats(db, team_id)
    print(f"Answered by Novaro Brain: {stats['brainPct']}% ({stats['brainAnswered']}/{stats['totalInteractions']})")
    savings = stats["brainAnswered"] * SAVINGS_INR_PER_BRAIN_HIT
    print(f"External calls saved: {stats['externalCallsSaved']} · Est. savings: ₹{savings:.2f}")
    print(f"Knowledge entries: {stats['knowledgeEntries']} · Feedback events: {stats['feedbackCount']}")

    analytics = await brain_analytics(db, team_id=team_id, range_key="30d")
    gaps = analytics.get("knowledgeGaps") or []
    if gaps:
        print("Top knowledge gaps (features escalating to external AI):")
        for g in gaps[:3]:
            print(f"  · {g.get('feature')}: {g.get('escalationCount', g.get('count', 0))} escalations")
    else:
        print("Knowledge gaps: none yet (more external-AI usage will surface them)")

    print(f"\nSavings model: ₹{SAVINGS_INR_PER_BRAIN_HIT}/brain hit (heuristic vs external cascade)")
    print("\nDone — Novaro Brain demo complete.")


async def main() -> None:
    from app.config import settings as cfg

    if not cfg.brain_enabled:
        cfg.brain_enabled = True

    team_id = ObjectId()
    user_id = ObjectId()

    # Prefer live Mongo when running in a seeded environment
    try:
        from app.db import close_db, connect_db, get_client

        await connect_db()
        db = get_client().get_default_database()
        team = await db.teams.find_one({})
        user = await db.users.find_one({}) if team else None
        if team and user:
            print("Using live MongoDB\n")
            await run_demo(db, team["_id"], user["_id"])
            await close_db()
            return
        await close_db()
    except Exception as exc:
        print(f"Live Mongo unavailable ({exc}) — using FakeDB\n")

    db = FakeDB()
    await run_demo(db, team_id, user_id)


if __name__ == "__main__":
    asyncio.run(main())
