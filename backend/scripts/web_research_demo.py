#!/usr/bin/env python3
"""Demo: cited web answer + deep research PDF (live DB or mocked fallback)."""

from __future__ import annotations

import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.brain.web_research_engine import WebSource, run_cited_web_answer, run_deep_research_report
from app.services.strategist.research import export_research_pdf
from tests.fake_mongo import FakeDB
from bson import ObjectId


MOCK_SOURCES = [
    WebSource(
        title="Instagram Reels Best Practices 2025 — Social Media Examiner",
        url="https://www.socialmediaexaminer.com/example-reels-2025",
        snippet="Short-form video continues to dominate; hook in first 2 seconds.",
        excerpt="Reels under 30 seconds with strong hooks outperform longer cuts. Post 4–7 times per week for local brands.",
        query="Instagram Reels best practices 2025",
    ),
    WebSource(
        title="Meta Business — Video creative tips",
        url="https://www.facebook.com/business/help/example-video",
        snippet="Use native text overlays and clear CTAs.",
        excerpt="Vertical 9:16, captions on, brand logo in safe zone.",
        query="Instagram Reels best practices 2025 overview facts",
    ),
]


async def _mocked_demo() -> None:
    db = FakeDB()
    team_id = ObjectId()
    user_id = ObjectId()
    client_id = str(ObjectId())

    cited_answer = (
        "Reels in 2025 favor **short hooks and vertical 9:16** formats. "
        "Post consistently (4–7×/week) and use on-screen captions "
        "[Social Media Examiner](https://www.socialmediaexaminer.com/example-reels-2025). "
        "Meta recommends native text overlays and clear CTAs "
        "[Meta Business](https://www.facebook.com/business/help/example-video).\n\n"
        "---\n**Sources:**\n"
        "1. [Instagram Reels Best Practices 2025 — Social Media Examiner]"
        "(https://www.socialmediaexaminer.com/example-reels-2025)\n"
        "2. [Meta Business — Video creative tips]"
        "(https://www.facebook.com/business/help/example-video)"
    )

    report_md = """# Executive summary
AI marketing automation helps small agencies scale client delivery without linear headcount growth.

## Key findings
- Agencies adopting workflow automation report faster campaign turnaround [Social Media Examiner](https://www.socialmediaexaminer.com/example-reels-2025).
- Vertical video + CRM-triggered email remain high-ROI channels for India SMBs [Meta Business](https://www.facebook.com/business/help/example-video).

## Recommendations
1. Automate weekly reporting pulls from CRM + ads APIs.
2. Use Brain-stored playbooks before generating net-new strategy each time.

## Risks & caveats
- Tool fragmentation increases setup cost; standardize on one stack first.

## Methodology
4 web queries, 2 pages fetched, synthesized with Novaro Strategist."""

    with patch(
        "app.services.brain.web_research_engine.multi_search",
        new_callable=AsyncMock,
        return_value=MOCK_SOURCES,
    ), patch(
        "app.services.brain.web_research_engine.get_fresh_brain_research",
        new_callable=AsyncMock,
        return_value=None,
    ), patch(
        "app.services.brain.web_research_engine.synthesize_cited_answer",
        new_callable=AsyncMock,
        return_value=(cited_answer, {"finalProvider": "groq", "webResearchUsed": True}),
    ), patch(
        "app.services.brain.web_research_engine.store_research_in_brain",
        new_callable=AsyncMock,
        return_value="brain-entry-demo",
    ), patch(
        "app.services.brain.web_research_engine.synthesize_deep_report",
        new_callable=AsyncMock,
        return_value=(report_md, {"mode": "deep-research", "finalProvider": "claude"}),
    ), patch(
        "app.services.brain.rag.build_rag_context",
        new_callable=AsyncMock,
        return_value=("", []),
    ):
        q1 = "What are the latest Instagram Reels best practices in 2025?"
        print("=" * 60)
        print("NORMAL — Cited web answer (mocked sources)")
        print("=" * 60)
        cited = await run_cited_web_answer(
            db, team_id=team_id, user_id=user_id, query=q1, client_id=client_id, force_refresh=True
        )
        print(f"Q: {q1}\n")
        print(cited.answer_markdown)
        print()

        topic = "AI marketing automation for small agencies in India"
        print("=" * 60)
        print("DEEP RESEARCH — Full report + PDF")
        print("=" * 60)
        deep = await run_deep_research_report(
            db,
            team_id=team_id,
            user_id=user_id,
            topic=topic,
            client_id=client_id,
            client_name="Demo Client",
            force_refresh=True,
        )
        sources = [s.to_dict() if hasattr(s, "to_dict") else s for s in MOCK_SOURCES]
        pdf = export_research_pdf(
            title=f"Research: {topic}",
            client_name="Demo Client",
            report_markdown=deep.report_markdown,
            sources=sources,
        )
        out_path = os.path.join(os.path.dirname(__file__), "..", "web_research_demo.pdf")
        with open(out_path, "wb") as f:
            f.write(pdf)
        print(f"Topic: {topic}")
        print(f"PDF: {out_path} ({len(pdf):,} bytes)\n")
        print(deep.report_markdown[:700], "…")


async def _live_demo() -> None:
    from app.db import close_db, connect_db, get_client

    await connect_db()
    db = get_client().get_default_database()
    user = await db.users.find_one({"email": "chaudharykuldip453@gmail.com"}) or await db.users.find_one({})
    client = await db.clients.find_one({}) if user else None
    if not user:
        raise RuntimeError("No user")

    client_id = str(client["_id"]) if client else None
    client_name = client.get("name", "") if client else ""

    q1 = "What are the latest Instagram Reels best practices in 2025?"
    print("=" * 60)
    print("NORMAL — Cited web answer (live)")
    print("=" * 60)
    cited = await run_cited_web_answer(
        db, team_id=user["teamId"], user_id=user["_id"], query=q1, client_id=client_id, force_refresh=True
    )
    print(f"Q: {q1}\n{cited.answer_markdown[:900]}\n")

    topic = "AI marketing automation for small agencies in India"
    deep = await run_deep_research_report(
        db,
        team_id=user["teamId"],
        user_id=user["_id"],
        topic=topic,
        client_id=client_id,
        client_name=client_name,
        force_refresh=True,
    )
    pdf = export_research_pdf(
        title=f"Research: {topic}",
        client_name=client_name or "Agency",
        report_markdown=deep.report_markdown,
        sources=deep.sources,
    )
    out_path = os.path.join(os.path.dirname(__file__), "..", "web_research_demo.pdf")
    with open(out_path, "wb") as f:
        f.write(pdf)
    print("=" * 60)
    print("DEEP RESEARCH — PDF exported")
    print("=" * 60)
    print(f"PDF: {out_path} ({len(pdf):,} bytes)")
    await close_db()


async def main() -> None:
    try:
        await _live_demo()
    except Exception as exc:
        print(f"(Live demo unavailable: {exc})\n→ Running mocked demo with sample citations.\n")
        await _mocked_demo()


if __name__ == "__main__":
    asyncio.run(main())
