"""Daily AI briefing per client — metrics, insights, Plan B."""

from __future__ import annotations

from datetime import date

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai_assistant import BriefingPlanB, BriefingPriority
from app.models.common import utc_now
from app.services.ai_generator import generate_json
from app.services.ai_proposals import create_proposal
from app.services.context import format_client_context, get_client_doc, summarize_client_metrics
from app.utils.crud import parse_object_id


async def generate_daily_briefing(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    user: dict,
    force: bool = False,
) -> dict:
    """Generate briefing, write insights with pending approval, return briefing doc."""
    today = date.today()
    client_oid = parse_object_id(client_id, "clientId")

    if not force:
        existing = await db.briefings.find_one(
            {"clientId": client_oid, "briefingDate": today.isoformat()}
        )
        if existing:
            return existing

    client = await get_client_doc(db, client_id)
    metrics = await summarize_client_metrics(db, client_id, days=30)
    metrics_7 = await summarize_client_metrics(db, client_id, days=7)

    prompt = (
        f"Generate a daily marketing briefing for the agency team.\n\n"
        f"Client:\n{format_client_context(client)}\n\n"
        f"30-day metrics:\n{metrics}\n\n"
        f"7-day metrics:\n{metrics_7}\n\n"
        "Return ONLY valid JSON:\n"
        "{\n"
        '  "summary": "2-3 sentence executive summary",\n'
        '  "priorities": [\n'
        '    {"rank":1,"title":"...","detail":"specific action","type":"good|warn|act"}\n'
        "  ],\n"
        '  "planB": {"trigger":"when X underperforms","action":"do Y instead","expectedImpact":"..."}\n'
        "}\n"
        "Provide 3-5 priorities sorted by rank. Include planB when any metric is weak."
    )

    data = await generate_json(prompt, max_tokens=2000)
    summary = data.get("summary", "")
    priorities_raw = data.get("priorities", [])[:5]
    plan_b_raw = data.get("planB")

    priorities = [BriefingPriority.model_validate(p) for p in priorities_raw]
    plan_b = BriefingPlanB.model_validate(plan_b_raw) if plan_b_raw else None

    now = utc_now()
    insight_ids: list[str] = []
    proposal_ids: list[str] = []

    for p in priorities:
        if p.type != "act":
            ins = await db.insights.insert_one(
                {
                    "clientId": client_oid,
                    "type": p.type,
                    "text": f"{p.title}: {p.detail}",
                    "sourceMetricIds": [],
                    "category": "daily_briefing",
                    "approval": {"status": "none"},
                    "createdAt": now,
                }
            )
        else:
            ins = await db.insights.insert_one(
                {
                    "clientId": client_oid,
                    "type": "act",
                    "text": f"{p.title}: {p.detail}",
                    "sourceMetricIds": [],
                    "category": "daily_briefing",
                    "approval": {"status": "pending"},
                    "createdAt": now,
                }
            )
        insight_ids.append(str(ins.inserted_id))

    if plan_b:
        prop = await create_proposal(
            db,
            client_id=client_id,
            kind="save_strategy_draft",
            label=f"Plan B: {plan_b.trigger[:60]}",
            payload={
                "goal": f"Plan B — {plan_b.trigger}",
                "planMarkdown": (
                    f"## Plan B\n\n**Trigger:** {plan_b.trigger}\n\n"
                    f"**Action:** {plan_b.action}\n\n"
                    f"**Expected impact:** {plan_b.expected_impact}"
                ),
                "channels": [],
            },
            user=user,
            source="briefing",
        )
        proposal_ids.append(str(prop["_id"]))

    briefing_doc = {
        "clientId": client_oid,
        "briefingDate": today.isoformat(),
        "summary": summary,
        "priorities": [p.model_dump(by_alias=True, mode="json") for p in priorities],
        "planB": plan_b.model_dump(by_alias=True, mode="json") if plan_b else None,
        "insightIds": insight_ids,
        "proposalIds": proposal_ids,
        "createdAt": now,
    }
    result = await db.briefings.insert_one(briefing_doc)
    briefing_doc["_id"] = result.inserted_id

    from app.services.flow_orchestrator import emit_flow_event

    act_count = sum(1 for p in priorities if p.type == "act")
    await emit_flow_event(
        db,
        event_type="briefing.generated",
        client_id=client_id,
        payload={
            "briefingId": str(result.inserted_id),
            "proposalCount": len(proposal_ids),
            "actCount": act_count,
            "insightIds": insight_ids,
        },
    )

    return briefing_doc


async def run_daily_briefings_for_all_clients(db: AsyncIOMotorDatabase) -> dict:
    """Scheduled job: generate briefings for all active clients."""
    user = await db.users.find_one({}, sort=[("createdAt", 1)])
    if user is None:
        return {"generated": 0}

    count = 0
    async for client in db.clients.find({"status": {"$ne": "archived"}}):
        try:
            await generate_daily_briefing(
                db, client_id=str(client["_id"]), user=user, force=False
            )
            count += 1
        except Exception:
            pass
    return {"generated": count}
