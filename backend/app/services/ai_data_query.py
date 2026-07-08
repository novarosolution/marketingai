"""Smart search / ask-your-data — free query plan, Claude verification."""

from __future__ import annotations

import json
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.ai_cascade import cascade_generate_json, cascade_generate_text
from app.services.ai_client_context import prepare_client_ai, build_client_system
from app.utils.crud import parse_object_id

QUERY_SYS = """
You answer questions about the client's CRM, deals, campaigns, and analytics.
Use ONLY the data snapshot provided — never invent numbers.
You PROPOSE insights only — never claim actions were taken.
"""


async def _client_data_snapshot(db: AsyncIOMotorDatabase, client_id: str) -> dict[str, Any]:
    """Aggregate lightweight counts and samples for the query planner."""
    cid = parse_object_id(client_id)
    contacts = await db.contacts.count_documents({"clientId": cid})
    open_deals = await db.deals.count_documents({"clientId": cid, "status": "open"})
    deal_pipeline = await db.deals.aggregate(
        [
            {"$match": {"clientId": cid, "status": "open"}},
            {"$group": {"_id": "$stage", "count": {"$sum": 1}, "value": {"$sum": "$value"}}},
        ]
    ).to_list(20)
    campaigns = await db.email_campaigns.count_documents({"clientId": cid})
    social_drafts = await db.social_posts.count_documents({"clientId": cid, "status": "draft"})
    recent_deals = await db.deals.find({"clientId": cid}).sort("updatedAt", -1).limit(5).to_list(5)
    return {
        "contacts": contacts,
        "openDeals": open_deals,
        "dealsByStage": [
            {"stage": r["_id"], "count": r["count"], "valueInr": r.get("value", 0)}
            for r in deal_pipeline
        ],
        "emailCampaigns": campaigns,
        "socialDrafts": social_drafts,
        "recentDeals": [
            {
                "title": d.get("title"),
                "stage": d.get("stage"),
                "valueInr": d.get("value", 0),
                "probability": d.get("probability"),
            }
            for d in recent_deals
        ],
    }


def _looks_like_data_query(message: str) -> bool:
    lower = message.lower().strip()
    triggers = (
        "show me",
        "how many",
        "list ",
        "what are",
        "count ",
        "total ",
        "deals",
        "contacts",
        "campaigns",
        "pipeline",
        "revenue",
        "leads",
        "open ",
    )
    return any(t in lower for t in triggers)


async def answer_data_query(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    question: str,
    team_id,
    user_id=None,
) -> tuple[str, dict[str, Any]]:
    """
    draft+finalize: free model drafts answer from snapshot, Claude verifies accuracy.
    """
    pkg = await prepare_client_ai(db, client_id, include_metrics=True, include_activity=True)
    system = build_client_system(QUERY_SYS, pkg)
    snapshot = await _client_data_snapshot(db, client_id)

    prompt = (
        f"Question: {question}\n\n"
        f"Data snapshot (JSON):\n{json.dumps(snapshot, indent=2)}\n\n"
        f"Client knowledge base excerpt:\n{pkg.knowledge_base[:3000]}\n\n"
        "Answer clearly with specific numbers from the snapshot. Use ₹ for currency."
    )
    text, trace = await cascade_generate_text(
        db,
        prompt,
        system=system,
        max_tokens=1200,
        feature="data_query",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    return text, {**trace, "snapshot": snapshot}


async def summarize_transcript_to_activity(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str,
    transcript: str,
    team_id,
    user_id=None,
) -> dict[str, Any]:
    """Summarize a call/voice note into CRM activity fields."""
    prompt = (
        f"Transcript:\n{transcript[:4000]}\n\n"
        "Return JSON only:\n"
        '{"summary":"2-3 sentences","nextStep":"one action","sentiment":"positive|neutral|negative",'
        '"tags":["tag1"],"intent":"inquiry|complaint|booking|other"}'
    )
    data, trace = await cascade_generate_json(
        db,
        prompt,
        system="You summarize sales calls for a Gujarat digital marketing agency CRM.",
        max_tokens=500,
        feature="thread_summary",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    return {**data, "trace": trace}
