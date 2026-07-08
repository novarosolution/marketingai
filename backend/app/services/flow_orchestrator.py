"""Cross-module domain events — connects CRM, workflows, billing, AI, content."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.workflow_engine import emit_workflow_event
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

DEFAULT_THRESHOLDS: list[dict[str, Any]] = [
    {"minScore": 30, "lifecycleStage": "mql", "createDeal": False},
    {"minScore": 50, "lifecycleStage": "sql", "createDeal": True, "dealValue": 25000},
]


async def log_contact_activity(
    db: AsyncIOMotorDatabase,
    contact_id: str,
    *,
    body: str,
    activity_type: str = "note",
    by: str = "Novaro Flow",
    meta: dict | None = None,
) -> str:
    """Write a timeline entry on the contact."""
    now = utc_now()
    doc: dict[str, Any] = {
        "contactId": parse_object_id(contact_id),
        "type": activity_type,
        "body": body[:2000],
        "by": by,
        "at": now,
    }
    if meta:
        doc["meta"] = meta
    result = await db.activities.insert_one(doc)
    await db.contacts.update_one(
        {"_id": parse_object_id(contact_id)},
        {"$set": {"lastActivityAt": now}},
    )
    return str(result.inserted_id)


async def emit_flow_event(
    db: AsyncIOMotorDatabase,
    *,
    event_type: str,
    client_id: str,
    contact_id: str | None = None,
    payload: dict | None = None,
) -> dict[str, Any]:
    """Dispatch a domain event to cross-module handlers."""
    payload = payload or {}
    handlers = {
        "form.submitted": _on_form_submitted,
        "score.updated": _on_score_updated,
        "appointment.booked": _on_appointment_booked,
        "invoice.paid": _on_invoice_paid,
        "invoice.sent": _on_invoice_sent,
        "strategy.created": _on_strategy_created,
        "content.scheduled": _on_content_scheduled,
        "content.posted": _on_content_engagement,
        "client.onboarded": _on_client_onboarded,
        "briefing.generated": _on_briefing_generated,
        "campaign.created": _on_campaign_from_strategy,
    }
    handler = handlers.get(event_type)
    if not handler:
        return {"handled": False, "event": event_type}
    try:
        result = await handler(
            db,
            client_id=client_id,
            contact_id=contact_id,
            payload=payload,
        )
        return {"handled": True, "event": event_type, **result}
    except Exception:
        logger.exception("Flow handler failed: %s", event_type)
        return {"handled": False, "event": event_type, "error": True}


async def get_score_thresholds(
    db: AsyncIOMotorDatabase, client_id: str
) -> list[dict[str, Any]]:
    oid = parse_object_id(client_id, "clientId")
    doc = await db.lead_scoring_config.find_one({"clientId": oid})
    if doc and doc.get("thresholds"):
        return doc["thresholds"]
    global_doc = await db.lead_scoring_config.find_one({"clientId": None})
    if global_doc and global_doc.get("thresholds"):
        return global_doc["thresholds"]
    return DEFAULT_THRESHOLDS


async def _on_form_submitted(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    if not contact_id:
        return {}
    utm = payload.get("utm") or {}
    tags: list[str] = []
    if utm.get("source"):
        tags.append(f"utm:{utm['source']}")
    if utm.get("campaign"):
        tags.append(f"campaign:{utm['campaign']}")
    if tags:
        await db.contacts.update_one(
            {"_id": parse_object_id(contact_id)},
            {
                "$addToSet": {"tags": {"$each": tags}},
                "$set": {"utm": utm, "lastActivityAt": utc_now()},
            },
        )
    await log_contact_activity(
        db,
        contact_id,
        body=(
            f"Flow A — Lead captured via {payload.get('source', 'form')}"
            + (f" (UTM: {utm.get('source', '')}/{utm.get('campaign', '')})" if utm else "")
        ),
        by="Flow A",
    )
    return {"tags": tags}


async def _on_score_updated(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    if not contact_id:
        return {}
    new_score = payload.get("newScore", 0)
    prev_score = payload.get("prevScore", 0)
    contact = await db.contacts.find_one({"_id": parse_object_id(contact_id)})
    if not contact:
        return {}

    thresholds = await get_score_thresholds(db, client_id)
    actions: list[str] = []
    client_oid = parse_object_id(client_id)

    for rule in sorted(thresholds, key=lambda r: r.get("minScore", 0)):
        min_score = rule.get("minScore", 0)
        if prev_score < min_score <= new_score:
            stage = rule.get("lifecycleStage")
            if stage and contact.get("lifecycleStage") != stage:
                await db.contacts.update_one(
                    {"_id": contact["_id"]},
                    {"$set": {"lifecycleStage": stage, "lastActivityAt": utc_now()}},
                )
                await log_contact_activity(
                    db,
                    contact_id,
                    body=f"Flow A — Score reached {new_score}: lifecycle → {stage}",
                    activity_type="status",
                    by="Lead scoring",
                )
                await emit_workflow_event(
                    db,
                    client_id=client_id,
                    trigger_type="stage_change",
                    contact_id=contact_id,
                    event={
                        "fromStage": contact.get("lifecycleStage"),
                        "toStage": stage,
                    },
                )
                actions.append(f"stage:{stage}")

            if rule.get("createDeal"):
                existing = await db.deals.find_one(
                    {
                        "clientId": client_oid,
                        "contactId": contact["_id"],
                        "status": "open",
                    }
                )
                if not existing:
                    pipeline = await db.pipelines.find_one({"clientId": client_oid})
                    stages = (
                        pipeline.get("stages", ["Discovery", "Proposal", "Won"])
                        if pipeline
                        else ["Discovery", "Proposal", "Won"]
                    )
                    now = utc_now()
                    deal_doc = {
                        "clientId": client_oid,
                        "contactId": contact["_id"],
                        "pipelineId": pipeline["_id"] if pipeline else None,
                        "title": f"Inbound — {contact.get('name', 'Lead')}",
                        "value": rule.get("dealValue", 25000),
                        "stage": stages[0] if stages else "Discovery",
                        "probability": 20,
                        "status": "open",
                        "expectedCloseDate": (now + timedelta(days=30)).isoformat(),
                        "createdAt": now,
                        "updatedAt": now,
                    }
                    deal_id = (await db.deals.insert_one(deal_doc)).inserted_id
                    await log_contact_activity(
                        db,
                        contact_id,
                        body=f"Flow A — Deal created in pipeline (score {new_score})",
                        by="Lead scoring",
                    )
                    actions.append(f"deal:{deal_id}")

    return {"actions": actions}


async def _on_appointment_booked(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    if not contact_id:
        return {}
    from app.services.lead_scoring import apply_score_event

    await apply_score_event(
        db,
        contact_id=contact_id,
        event_type="meeting",
        client_id=client_id,
    )
    contact = await db.contacts.find_one({"_id": parse_object_id(contact_id)})
    new_score = contact.get("score", 0) if contact else 0
    await emit_flow_event(
        db,
        event_type="score.updated",
        client_id=client_id,
        contact_id=contact_id,
        payload={"newScore": new_score, "prevScore": new_score - 12},
    )
    await emit_workflow_event(
        db,
        client_id=client_id,
        trigger_type="stage_change",
        contact_id=contact_id,
        event={"toStage": "sql", "fromStage": contact.get("lifecycleStage") if contact else "lead"},
    )
    await log_contact_activity(
        db,
        contact_id,
        body=f"Flow A — Appointment booked: {payload.get('service', 'consultation')}",
        activity_type="meeting",
        by="Flow A",
    )
    return {"scored": True}


async def _on_invoice_sent(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    if contact_id:
        await log_contact_activity(
            db,
            contact_id,
            body=f"Flow A — Invoice sent: {payload.get('invoiceNumber', '')}",
            by="Invoicing",
        )
    return {}


async def _on_invoice_paid(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    invoice_id = payload.get("invoiceId", "")
    if not contact_id and invoice_id:
        inv = await db.invoices.find_one({"_id": parse_object_id(invoice_id)})
        if inv and inv.get("contactId"):
            contact_id = str(inv["contactId"])
        if inv and not client_id:
            client_id = str(inv["clientId"])

    if not contact_id:
        return {}

    contact = await db.contacts.find_one({"_id": parse_object_id(contact_id)})
    if not contact:
        return {}

    prev_stage = contact.get("lifecycleStage", "lead")
    now = utc_now()
    await db.contacts.update_one(
        {"_id": contact["_id"]},
        {"$set": {"lifecycleStage": "customer", "lastActivityAt": now}},
    )
    await log_contact_activity(
        db,
        contact_id,
        body="Flow A — Payment received: contact promoted to customer",
        activity_type="status",
        by="Flow A",
    )

    if prev_stage != "customer":
        await emit_workflow_event(
            db,
            client_id=client_id,
            trigger_type="stage_change",
            contact_id=contact_id,
            event={"fromStage": prev_stage, "toStage": "customer"},
        )

    review_sent = False
    try:
        from app.services.review_requests import send_review_request

        await send_review_request(
            db,
            client_id=client_id,
            contact_id=contact_id,
            channels=["email"],
            trigger="purchase",
        )
        review_sent = True
        await log_contact_activity(
            db,
            contact_id,
            body="Flow A — Review request sent after purchase",
            by="Reviews",
        )
    except Exception:
        logger.debug("Review request skipped (provider or consent)", exc_info=True)

    referred_by = contact.get("referredBy") or contact.get("customFields", {}).get(
        "referredBy"
    )
    if referred_by:
        await db.referrals.insert_one(
            {
                "clientId": parse_object_id(client_id),
                "referrerContactId": parse_object_id(str(referred_by)),
                "referredContactId": contact["_id"],
                "invoiceId": parse_object_id(invoice_id) if invoice_id else None,
                "status": "converted",
                "rewardStatus": "pending",
                "createdAt": now,
            }
        )
        await log_contact_activity(
            db,
            contact_id,
            body="Flow A — Referral conversion logged",
            by="Referrals",
        )

    return {"customer": True, "reviewSent": review_sent}


async def _on_strategy_created(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    """Flow B — strategy → draft campaigns."""
    strategy_id = payload.get("strategyId", "")
    channels = payload.get("channels") or []
    goal = payload.get("goal", "Campaign from strategy")
    client_oid = parse_object_id(client_id)
    now = utc_now()
    created: list[str] = []

    for channel in channels[:5]:
        doc = {
            "clientId": client_oid,
            "name": f"{goal[:40]} — {channel}",
            "channel": channel.lower(),
            "status": "draft",
            "budget": 0,
            "spend": 0,
            "startDate": now.date().isoformat(),
            "endDate": (now + timedelta(days=30)).date().isoformat(),
            "strategyId": parse_object_id(strategy_id) if strategy_id else None,
            "kpis": {"roas": 0, "leads": 0, "conversions": 0},
            "createdAt": now,
        }
        cid = (await db.campaigns.insert_one(doc)).inserted_id
        created.append(str(cid))

    await db.flow_logs.insert_one(
        {
            "clientId": client_oid,
            "flow": "B",
            "step": "strategy_to_campaigns",
            "strategyId": strategy_id,
            "campaignIds": created,
            "createdAt": now,
        }
    )
    return {"campaignIds": created}


async def _on_campaign_from_strategy(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    return await _on_strategy_created(
        db, client_id=client_id, contact_id=contact_id, payload=payload
    )


async def _on_content_scheduled(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    """Flow C — content calendar item → social post queue."""
    from app.services.content_flow import promote_content_to_social

    content_id = payload.get("contentId", "")
    if not content_id:
        return {}
    post_id = await promote_content_to_social(db, content_id=content_id)
    await db.flow_logs.insert_one(
        {
            "clientId": parse_object_id(client_id),
            "flow": "C",
            "step": "content_to_social",
            "contentId": content_id,
            "socialPostId": post_id,
            "createdAt": utc_now(),
        }
    )
    return {"socialPostId": post_id}


async def _on_content_engagement(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    """Flow C — flag top post for repurpose."""
    post_id = payload.get("postId", "")
    if not post_id:
        return {}
    await db.social_posts.update_one(
        {"_id": parse_object_id(post_id)},
        {"$set": {"repurposeSuggested": True, "repurposeHint": "repurpose into Reel/ad"}},
    )
    return {"repurposeSuggested": True}


async def _on_client_onboarded(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    """Flow D — clone brand kit, default dashboard, onboarding tasks."""
    client_oid = parse_object_id(client_id)
    template_id = payload.get("templateClientId")
    now = utc_now()
    counts: dict[str, int] = {}

    if template_id:
        template = await db.brand_kits.find_one(
            {"clientId": parse_object_id(template_id)}
        )
        if template:
            kit = {k: v for k, v in template.items() if k not in ("_id", "clientId")}
            kit["clientId"] = client_oid
            kit["createdAt"] = now
            await db.brand_kits.insert_one(kit)
            counts["brand_kit"] = 1

    dashboard = {
        "clientId": client_oid,
        "name": "Overview",
        "widgets": [
            {"type": "kpi", "metric": "leads", "title": "Leads"},
            {"type": "kpi", "metric": "roas", "title": "ROAS"},
            {"type": "chart", "metric": "revenue", "title": "Revenue trend"},
        ],
        "createdAt": now,
    }
    await db.custom_dashboards.insert_one(dashboard)
    counts["dashboard"] = 1

    await db.tasks.insert_one(
        {
            "clientId": client_oid,
            "title": "Connect ad integrations (Meta + Google)",
            "assigneeId": "",
            "status": "todo",
            "priority": "high",
            "due": (now + timedelta(days=3)).isoformat(),
            "relatedTo": {"type": "onboarding", "id": client_id},
            "createdAt": now,
            "updatedAt": now,
        }
    )
    counts["tasks"] = 1

    await db.clients.update_one(
        {"_id": client_oid},
        {"$set": {"status": "active", "onboardingCompletedAt": now, "updatedAt": now}},
    )

    await db.flow_logs.insert_one(
        {
            "clientId": client_oid,
            "flow": "D",
            "step": "onboarding_complete",
            "counts": counts,
            "createdAt": now,
        }
    )
    return counts


async def _on_briefing_generated(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None,
    payload: dict,
) -> dict:
    """Flow E — notify client owner team about daily briefing."""
    from app.services.notification_service import notify_user

    client = await db.clients.find_one({"_id": parse_object_id(client_id)})
    if not client:
        return {}

    team_id = client.get("teamId")
    if not team_id:
        return {}

    briefing_id = payload.get("briefingId", "")
    proposal_count = payload.get("proposalCount", 0)
    act_count = payload.get("actCount", 0)
    link = f"{settings.frontend_origin.rstrip('/')}/?briefing={briefing_id}"

    notified = 0
    async for user in db.users.find({"teamId": team_id, "role": {"$in": ["founder", "manager"]}}):
        await notify_user(
            db,
            user_id=str(user["_id"]),
            ntype="daily_briefing",
            title=f"Daily briefing ready — {client.get('name', 'client')}",
            body=(
                f"{act_count} actions need approval"
                if act_count
                else "Review priorities and Plan B"
            ),
            link=link,
            client_id=client_id,
            send_email_alert=False,
        )
        notified += 1

    return {"notified": notified, "proposalCount": proposal_count}
