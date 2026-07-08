"""Weekly opportunity engine — free pattern scan, Claude recommendations."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.ai_cascade import cascade_generate_json
from app.services.ai_client_context import ROLE_CRM, build_client_system, prepare_client_ai
from app.services.context import get_client_doc, summarize_client_metrics
from app.utils.crud import parse_object_id

OPPORTUNITY_SYS = """
You are Novaro's agency growth analyst. Given SIGNAL FACTS about a client, identify concrete
growth opportunities. You PROPOSE actions only — never claim anything was sent, posted, or spent.

Return ONLY valid JSON:
{
  "opportunities": [
    {
      "kind": "untapped_channel|upsell|cross_sell|paused_campaign|reviews_to_chase|cold_leads",
      "title": "short headline",
      "reasoning": "2-3 sentences citing specific signal facts and client offerings",
      "recommendation": "one concrete next step for the agency team",
      "priority": 1,
      "signals": ["fact from data"],
      "draftAction": {
        "kind": "save_email_draft|save_whatsapp_broadcast_draft|save_social_posts_draft|save_strategy_draft",
        "label": "Draft: ...",
        "payload": {}
      }
    }
  ]
}
Provide 2-5 opportunities sorted by priority (1=highest). Reference client USPs and ₹ where relevant.
"""


def _week_start(d: date | None = None) -> str:
    d = d or date.today()
    monday = d - timedelta(days=d.weekday())
    return monday.isoformat()


async def gather_opportunity_signals(
    db: AsyncIOMotorDatabase,
    client_id: str,
) -> dict[str, Any]:
    """Deterministic facts for the AI pattern pass."""
    cid = parse_object_id(client_id)
    client = await get_client_doc(db, client_id)
    profile = client.get("brandProfile") or {}
    goals = profile.get("goals") or {}
    priority_channels = list(goals.get("priorityChannels") or [])
    offerings = [o.get("name", "") for o in (profile.get("offerings") or []) if o.get("name")]

    integrations = await db.integrations.find(
        {"clientId": cid, "status": "connected"}
    ).to_list(30)
    connected_providers = sorted({str(i.get("provider", "")) for i in integrations if i.get("provider")})

    channel_hints = {
        "instagram": "meta",
        "instagram reels": "meta",
        "facebook": "meta",
        "whatsapp": "whatsapp",
        "google": "google",
        "google business profile": "google_business",
        "linkedin": "linkedin",
        "email": "email",
    }
    untapped: list[str] = []
    for ch in priority_channels:
        hint = channel_hints.get(ch.lower(), ch.lower())
        if hint and not any(hint in p.lower() for p in connected_providers):
            untapped.append(f"{ch} (priority channel, not connected)")

    cutoff = utc_now() - timedelta(days=14)
    cold_contacts = await db.contacts.find(
        {
            "clientId": cid,
            "lifecycleStage": {"$in": ["lead", "mql"]},
            "$or": [
                {"updatedAt": {"$lt": cutoff}},
                {"updatedAt": {"$exists": False}},
            ],
        }
    ).sort("score", -1).limit(15).to_list(15)

    paused_sets = await db.ad_sets.find(
        {"clientId": cid, "status": {"$in": ["paused", "PAUSED"]}, "roas": {"$gte": 1.0}}
    ).sort("roas", -1).limit(8).to_list(8)

    unreplied_reviews = await db.reviews.find(
        {
            "clientId": cid,
            "$or": [
                {"reply": ""},
                {"reply": {"$exists": False}},
                {"replyText": ""},
            ],
        }
    ).sort("createdAt", -1).limit(10).to_list(10)

    open_deals = await db.deals.find({"clientId": cid, "status": "open"}).sort("value", -1).limit(8).to_list(8)
    won_recent = await db.deals.find(
        {
            "clientId": cid,
            "status": "won",
            "updatedAt": {"$gte": utc_now() - timedelta(days=90)},
        }
    ).sort("value", -1).limit(5).to_list(5)

    email_campaigns = await db.email_campaigns.count_documents({"clientId": cid})
    social_published = await db.social_posts.count_documents(
        {"clientId": cid, "status": {"$in": ["published", "sent"]}}
    )
    social_drafts = await db.social_posts.count_documents({"clientId": cid, "status": "draft"})

    return {
        "clientName": client.get("name", ""),
        "offerings": offerings[:8],
        "priorityChannels": priority_channels,
        "connectedIntegrations": connected_providers,
        "untappedChannels": untapped,
        "coldLeads": [
            {
                "name": c.get("name"),
                "stage": c.get("lifecycleStage"),
                "score": c.get("score", 0),
                "tags": c.get("tags", [])[:4],
            }
            for c in cold_contacts[:10]
        ],
        "pausedPromisingAdSets": [
            {
                "name": s.get("name"),
                "roas": s.get("roas"),
                "spendInr": s.get("spend", 0),
                "id": str(s["_id"]),
            }
            for s in paused_sets
        ],
        "unrepliedReviews": [
            {
                "author": r.get("author", "Customer"),
                "rating": r.get("rating", 5),
                "text": (r.get("text") or "")[:120],
                "id": str(r["_id"]),
            }
            for r in unreplied_reviews[:8]
        ],
        "openDeals": [
            {"title": d.get("title"), "valueInr": d.get("value", 0), "stage": d.get("stage")}
            for d in open_deals
        ],
        "recentWonDeals": [
            {"title": d.get("title"), "valueInr": d.get("value", 0)}
            for d in won_recent
        ],
        "emailCampaignCount": email_campaigns,
        "socialPublishedCount": social_published,
        "socialDraftCount": social_drafts,
    }


async def scan_client_opportunities(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    user: dict,
    force: bool = False,
) -> dict[str, Any]:
    """Run weekly scan; persist opportunities for the client."""
    week_of = _week_start()
    client_oid = parse_object_id(client_id)
    scan_id = str(uuid.uuid4())

    if not force:
        existing = await db.client_opportunities.find_one(
            {"clientId": client_oid, "weekOf": week_of, "status": {"$ne": "dismissed"}}
        )
        if existing:
            cursor = db.client_opportunities.find(
                {"clientId": client_oid, "weekOf": week_of}
            ).sort("priority", 1)
            opps = await cursor.to_list(20)
            return {
                "clientId": client_id,
                "weekOf": week_of,
                "scanId": opps[0].get("scanId", "") if opps else "",
                "opportunities": opps,
                "trace": {"cached": True},
                "contextUsed": None,
            }

    signals = await gather_opportunity_signals(db, client_id)
    metrics = await summarize_client_metrics(db, client_id, days=30)
    pkg = await prepare_client_ai(db, client_id)
    system = build_client_system(ROLE_CRM, pkg)

    import json

    prompt = (
        f"SIGNAL FACTS (JSON):\n{json.dumps(signals, indent=2)}\n\n"
        f"30-day metrics:\n{metrics}\n\n"
        "Identify 2-5 concrete growth opportunities for the agency to act on this week."
    )

    data, trace = await cascade_generate_json(
        db,
        prompt,
        system=f"{system}\n\n{OPPORTUNITY_SYS}",
        max_tokens=2000,
        feature="opportunity_scan",
        team_id=user.get("teamId"),
        client_id=client_id,
        user_id=user.get("_id"),
    )

    raw_opps = data.get("opportunities", []) if isinstance(data, dict) else []
    now = utc_now()

    await db.client_opportunities.delete_many(
        {"clientId": client_oid, "weekOf": week_of, "status": "open"}
    )

    saved: list[dict] = []
    for item in raw_opps[:6]:
        if not isinstance(item, dict):
            continue
        kind = item.get("kind", "cross_sell")
        if kind not in (
            "untapped_channel",
            "upsell",
            "cross_sell",
            "paused_campaign",
            "reviews_to_chase",
            "cold_leads",
        ):
            kind = "cross_sell"
        draft = item.get("draftAction") or item.get("draft_action") or {}
        doc = {
            "clientId": client_oid,
            "weekOf": week_of,
            "kind": kind,
            "title": str(item.get("title", "Growth opportunity"))[:200],
            "reasoning": str(item.get("reasoning", ""))[:2000],
            "recommendation": str(item.get("recommendation", ""))[:1000],
            "priority": int(item.get("priority", 3)),
            "status": "open",
            "signals": [str(s) for s in (item.get("signals") or [])[:8]],
            "draftAction": {
                "kind": str(draft.get("kind", "save_email_draft")),
                "label": str(draft.get("label", item.get("title", "Draft action")))[:200],
                "payload": draft.get("payload") if isinstance(draft.get("payload"), dict) else {},
            },
            "proposalId": None,
            "scanId": scan_id,
            "createdAt": now,
        }
        result = await db.client_opportunities.insert_one(doc)
        doc["_id"] = result.inserted_id
        saved.append(doc)

    ctx = pkg.context_used.model_dump(by_alias=True, mode="json") if pkg.context_used else None
    return {
        "clientId": client_id,
        "weekOf": week_of,
        "scanId": scan_id,
        "opportunities": saved,
        "trace": trace,
        "contextUsed": ctx,
    }


async def run_weekly_opportunity_scans(db: AsyncIOMotorDatabase) -> dict[str, int]:
    """Scheduled job: scan all active clients."""
    user = await db.users.find_one({}, sort=[("createdAt", 1)])
    if user is None:
        return {"scanned": 0}

    count = 0
    async for client in db.clients.find({"status": {"$ne": "archived"}}):
        try:
            await scan_client_opportunities(
                db,
                client_id=str(client["_id"]),
                user=user,
                force=True,
            )
            count += 1
        except Exception:
            pass
    return {"scanned": count}
