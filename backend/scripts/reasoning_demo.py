#!/usr/bin/env python3
"""Demo: simple fast path vs complex reasoned path (mocked cascade — no live API)."""

from __future__ import annotations

import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bson import ObjectId

from app.services.reasoning.classify import classify_question
from app.services.reasoning.pipeline import run_chat_with_reasoning
from tests.fake_mongo import FakeDB


async def demo_simple(db, team_id, user_id) -> None:
    q = "What's our CTR this week?"
    print("\n" + "=" * 60)
    print("SIMPLE QUESTION")
    print("=" * 60)
    print(f"Q: {q}")
    print(f"Route: {classify_question(q)}")

    with patch(
        "app.services.reasoning.pipeline.try_brain_answer",
        new_callable=AsyncMock,
        return_value=("Your CTR this week is **2.4%** across active campaigns.", {"brainRoute": "hit", "brainConfidence": 0.92}),
    ):
        result = await run_chat_with_reasoning(
            db,
            message=q,
            system="You are Novaro Strategist.",
            team_id=team_id,
            client_id=None,
            user_id=user_id,
        )

    print(f"Path: {result.reasoning_path} · complexity={result.trace.get('complexity')}")
    print(f"A: {result.reply}")


async def demo_complex(db, team_id, user_id) -> None:
    q = (
        "Compare our Meta vs Google performance for Sahaj Clinic, "
        "analyze why leads dropped last month, and propose a step-by-step action plan for next week."
    )
    print("\n" + "=" * 60)
    print("COMPLEX QUESTION")
    print("=" * 60)
    print(f"Q: {q[:80]}…")
    print(f"Route: {classify_question(q)}")

    plan = {
        "steps": [
            {"step": 1, "action": "Compare Meta vs Google CPL and CTR", "source": "metrics"},
            {"step": 2, "action": "Diagnose lead drop (creative, form, budget)", "source": "brain"},
            {"step": 3, "action": "Draft prioritized weekly action plan", "source": "general"},
        ],
        "keyPointsToAddress": ["channel comparison", "lead drop causes", "next-week plan"],
        "dataGaps": ["Offline conversion data"],
    }
    answer = (
        "**Meta vs Google:** Meta CPL is ₹420 vs Google ₹580; Meta drives more form fills.\n\n"
        "**Lead drop:** Longer form + fewer Hindi creatives likely reduced submissions.\n\n"
        "**Next week:** (1) Shorten landing form, (2) launch two Hindi video hooks, (3) shift 15% budget to top Meta ad set."
    )

    with patch(
        "app.services.reasoning.pipeline.assemble_legacy_style",
        new_callable=AsyncMock,
        return_value=(
            "METRICS:\nMeta CPL ₹420, Google ₹580. Leads down 18% MoM.\n\nBRAIN:\nSahaj prefers Hindi creatives.",
            [{"type": "metrics", "title": "Campaign stats"}, {"type": "brain", "title": "Client prefs"}],
            ["memory_retrieval", "search_brain"],
        ),
    ), patch(
        "app.services.reasoning.pipeline.cascade_generate_json",
        new_callable=AsyncMock,
        side_effect=[
            (plan, {"finalProvider": "groq"}),
            (
                {
                    "supportedClaims": ["Meta CPL lower", "Leads down 18%"],
                    "unsupportedClaims": [],
                    "needsRevision": False,
                    "revisedAnswer": "",
                },
                {"finalProvider": "groq"},
            ),
        ],
    ), patch(
        "app.services.reasoning.pipeline.cascade_generate_text",
        new_callable=AsyncMock,
        return_value=(answer, {"mode": "free-only", "finalProvider": "groq", "externalCall": True}),
    ):
        statuses: list[str] = []

        async def on_status(msg: str) -> None:
            statuses.append(msg)

        result = await run_chat_with_reasoning(
            db,
            message=q,
            system="You are Novaro Strategist.",
            team_id=team_id,
            client_id=None,
            user_id=user_id,
            on_status=on_status,
        )

    print(f"Path: {result.reasoning_path} · plan steps={result.trace.get('planStepCount')}")
    print(f"Status flow: {' → '.join(statuses)}")
    print(f"Self-check flags: {result.self_check_flags or 'none'}")
    print(f"A:\n{result.reply}")


async def main() -> None:
    db = FakeDB()
    team_id = ObjectId()
    user_id = ObjectId()
    await demo_simple(db, team_id, user_id)
    await demo_complex(db, team_id, user_id)
    print("\nDone — reasoning demo complete.")


if __name__ == "__main__":
    asyncio.run(main())
