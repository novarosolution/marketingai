"""Command center aggregator — attention queue, suggestions, status."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.command_center import (
    AttentionItem,
    ClientHealthChip,
    CommandCenterLayout,
    CommandCenterResponse,
    MorningBriefing,
    ProactiveSuggestion,
    ScheduledItem,
    StatusKpi,
)
from app.models.common import utc_now
from app.services.agency_overview import _health_score
from app.services.analytics import get_overview
from app.services.client_access import client_ids_for_user
from app.services.command_center.briefing import (
    generate_agency_morning_briefing,
    get_user_layout,
    _rag,
)
from app.services.predictions.engine import predict_deals
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)


async def _client_name_map(db, client_ids: list) -> dict[str, str]:
    names: dict[str, str] = {}
    for cid in client_ids:
        doc = await db.clients.find_one({"_id": cid}, projection={"name": 1})
        if doc:
            names[str(cid)] = doc.get("name", "Client")
    return names


def _apply_layout_filters(
    items: list[AttentionItem],
    layout: CommandCenterLayout,
) -> list[AttentionItem]:
    now = utc_now()
    out: list[AttentionItem] = []
    for item in items:
        if item.id in layout.dismissed_ids:
            item.dismissed = True
            continue
        until = layout.snoozed_until.get(item.id)
        if until:
            try:
                snooze_dt = datetime.fromisoformat(until.replace("Z", "+00:00"))
                if snooze_dt.replace(tzinfo=None) > now.replace(tzinfo=None):
                    item.snoozed = True
                    continue
            except Exception:
                pass
        out.append(item)
    out.sort(key=lambda x: -x.priority)
    return out


async def build_attention_queue(
    db: AsyncIOMotorDatabase,
    *,
    client_ids: list,
    names: dict[str, str],
    layout: CommandCenterLayout,
    limit: int = 25,
) -> list[AttentionItem]:
    today = date.today()
    today_str = today.isoformat()
    items: list[AttentionItem] = []

    for cid in client_ids:
        cid_str = str(cid)
        cname = names.get(cid_str, "Client")

        props = await db.ai_proposals.find({"clientId": cid, "status": "pending"}).sort(
            "createdAt", -1
        ).limit(5).to_list(5)
        for p in props:
            pid = str(p["_id"])
            items.append(
                AttentionItem(
                    id=f"proposal:{pid}",
                    kind="proposal",
                    priority=92,
                    clientId=cid_str,
                    clientName=cname,
                    title=p.get("action", {}).get("label") or "AI draft awaiting approval",
                    reason="Approval required before send/spend",
                    actionType="approve",
                    actionHref=f"/strategist?proposal={pid}",
                    actionLabel="Review",
                    proposalId=pid,
                )
            )

        try:
            deals_resp = await predict_deals(db, cid_str)
            for d in deals_resp.items:
                if not d.at_risk:
                    continue
                did = d.entity_id or ""
                items.append(
                    AttentionItem(
                        id=f"deal:{did}",
                        kind="deal_risk",
                        priority=85 if d.deal_value >= 50000 else 78,
                        clientId=cid_str,
                        clientName=cname,
                        title=d.deal_title or d.entity_label or "Deal",
                        reason="; ".join(d.reasons[:2]) if d.reasons else "Pipeline at risk",
                        actionType="open",
                        actionHref=f"/deals?highlight={did}",
                        actionLabel="Open deal",
                        dealId=did,
                    )
                )
        except Exception:
            pass

        overdue = await db.invoices.find({"clientId": cid, "status": "overdue"}).limit(3).to_list(3)
        for inv in overdue:
            iid = str(inv["_id"])
            items.append(
                AttentionItem(
                    id=f"invoice:{iid}",
                    kind="invoice",
                    priority=80,
                    clientId=cid_str,
                    clientName=cname,
                    title=f"Overdue invoice {inv.get('number', iid[:8])}",
                    reason=f"₹{float(inv.get('totalInr') or inv.get('amount') or 0):,.0f} outstanding",
                    actionType="open",
                    actionHref=f"/invoices?id={iid}",
                    actionLabel="Open",
                )
            )

        unread = await db.social_interactions.find(
            {"clientId": cid, "status": "unread"}
        ).limit(3).to_list(3)
        for msg in unread:
            mid = str(msg["_id"])
            items.append(
                AttentionItem(
                    id=f"message:{mid}",
                    kind="message",
                    priority=75,
                    clientId=cid_str,
                    clientName=cname,
                    title=(msg.get("text") or msg.get("body") or "Unread message")[:80],
                    reason="Unanswered inbox message",
                    actionType="draft_reply",
                    actionHref=f"/inbox?thread={mid}",
                    actionLabel="Reply",
                )
            )

        appts = await db.appointments.find(
            {
                "clientId": cid,
                "date": today_str,
                "status": {"$ne": "cancelled"},
            }
        ).limit(3).to_list(3)
        for a in appts:
            aid = str(a["_id"])
            items.append(
                AttentionItem(
                    id=f"appointment:{aid}",
                    kind="appointment",
                    priority=70,
                    clientId=cid_str,
                    clientName=cname,
                    title=a.get("title") or "Appointment today",
                    reason=f"Scheduled {a.get('startTime', '')}",
                    actionType="open",
                    actionHref=f"/appointments?id={aid}",
                    actionLabel="View",
                )
            )

        tasks = await db.tasks.find(
            {
                "clientId": cid,
                "status": {"$ne": "done"},
                "dueDate": {"$lte": today_str},
            }
        ).limit(3).to_list(3)
        for t in tasks:
            tid = str(t["_id"])
            items.append(
                AttentionItem(
                    id=f"task:{tid}",
                    kind="task",
                    priority=65,
                    clientId=cid_str,
                    clientName=cname,
                    title=t.get("title", "Task due"),
                    reason="Due today or overdue",
                    actionType="open",
                    actionHref=f"/tasks?id={tid}",
                    actionLabel="Open",
                )
            )

        reviews = await db.reviews.find(
            {"clientId": cid, "reply": {"$in": [None, ""]}}
        ).sort("createdAt", -1).limit(2).to_list(2)
        for r in reviews:
            rid = str(r["_id"])
            items.append(
                AttentionItem(
                    id=f"review:{rid}",
                    kind="review",
                    priority=60,
                    clientId=cid_str,
                    clientName=cname,
                    title=f"{r.get('rating', '?')}★ review — reply needed",
                    reason=(r.get("text") or "")[:100],
                    actionType="draft_reply",
                    actionHref=f"/reviews?id={rid}",
                    actionLabel="Draft reply",
                )
            )

        opps = await db.client_opportunities.find(
            {"clientId": cid, "status": "open"}
        ).sort("priority", 1).limit(2).to_list(2)
        for o in opps:
            oid = str(o["_id"])
            items.append(
                AttentionItem(
                    id=f"opportunity:{oid}",
                    kind="opportunity",
                    priority=55 + (6 - int(o.get("priority") or 3)),
                    clientId=cid_str,
                    clientName=cname,
                    title=o.get("title", "Growth opportunity"),
                    reason=o.get("reasoning", "")[:120],
                    actionType="draft_action",
                    actionHref=f"/growth/opportunities?clientId={cid_str}",
                    actionLabel="Draft action",
                    opportunityId=oid,
                )
            )

    filtered = _apply_layout_filters(items, layout)
    return filtered[:limit]


async def build_proactive_suggestions(
    db: AsyncIOMotorDatabase,
    *,
    client_ids: list,
    names: dict[str, str],
    limit: int = 8,
) -> list[ProactiveSuggestion]:
    suggestions: list[ProactiveSuggestion] = []
    for cid in client_ids:
        opps = await db.client_opportunities.find(
            {"clientId": cid, "status": "open"}
        ).sort("priority", 1).limit(2).to_list(2)
        cid_str = str(cid)
        cname = names.get(cid_str, "Client")
        for o in opps:
            oid = str(o["_id"])
            da = o.get("draftAction") or {}
            suggestions.append(
                ProactiveSuggestion(
                    id=f"suggest:{oid}",
                    clientId=cid_str,
                    clientName=cname,
                    title=o.get("title", ""),
                    reasoning=o.get("reasoning", ""),
                    kind=o.get("kind", ""),
                    actionLabel=da.get("label") or "Draft action",
                    opportunityId=oid,
                    proposalId=o.get("proposalId"),
                )
            )
    suggestions.sort(key=lambda s: s.title)
    return suggestions[:limit]


async def build_status_row(
    db: AsyncIOMotorDatabase,
    client_ids: list,
    names: dict[str, str],
    range_key: str = "7d",
) -> tuple[list[StatusKpi], list[ClientHealthChip], list[ScheduledItem]]:
    total_leads = 0
    total_pipeline = 0.0
    total_revenue = 0.0
    total_spend = 0.0
    leads_deltas: list[float] = []
    health_chips: list[ClientHealthChip] = []
    scheduled: list[ScheduledItem] = []

    today = date.today()
    tomorrow = today + timedelta(days=1)

    for cid in client_ids[:20]:
        cid_str = str(cid)
        cname = names.get(cid_str, "Client")
        try:
            overview = await get_overview(db, cid_str, range_key)  # type: ignore[arg-type]
            kpis = overview["kpis"]
            deltas = overview["deltas"]
            total_leads += int(kpis.get("leads") or 0)
            total_revenue += float(kpis.get("revenue") or 0)
            total_spend += float(kpis.get("spend") or 0)
            ld = deltas.get("leads")
            if ld is not None:
                leads_deltas.append(ld)
            health = _health_score(
                roas=float(kpis.get("roas") or 0),
                leads_delta=ld,
                conversion_rate=float(kpis.get("conversionRate") or 0),
                spend_vs_budget=float(kpis.get("spend") or 0) / max(float(kpis.get("budget") or 1), 1),
            )
            health_chips.append(
                ClientHealthChip(
                    clientId=cid_str,
                    clientName=cname,
                    healthScore=health,
                    rag=_rag(health),  # type: ignore[arg-type]
                    leadsDelta=ld,
                )
            )
        except Exception:
            pass

        open_deals = await db.deals.find({"clientId": cid, "status": "open"}).to_list(200)
        total_pipeline += sum(float(d.get("value") or 0) for d in open_deals)

        posts = await db.social_posts.find(
            {
                "clientId": cid,
                "status": "scheduled",
                "scheduledAt": {"$gte": today.isoformat(), "$lt": tomorrow.isoformat()},
            }
        ).limit(3).to_list(3)
        for p in posts:
            scheduled.append(
                ScheduledItem(
                    clientId=cid_str,
                    clientName=cname,
                    title=(p.get("caption") or p.get("idea") or "Scheduled post")[:60],
                    channel=p.get("platform", "social"),
                    scheduledAt=str(p.get("scheduledAt") or ""),
                )
            )

        sends = await db.email_campaigns.find(
            {
                "clientId": cid,
                "status": "scheduled",
                "scheduledAt": {"$gte": today.isoformat(), "$lt": tomorrow.isoformat()},
            }
        ).limit(2).to_list(2)
        for e in sends:
            scheduled.append(
                ScheduledItem(
                    clientId=cid_str,
                    clientName=cname,
                    title=e.get("name") or "Email send",
                    channel="email",
                    scheduledAt=str(e.get("scheduledAt") or ""),
                )
            )

    avg_delta = sum(leads_deltas) / len(leads_deltas) if leads_deltas else None
    kpis = [
        StatusKpi(
            label="Leads (7d)",
            value=str(total_leads),
            delta=avg_delta,
            trend="up" if avg_delta and avg_delta > 0 else "down" if avg_delta and avg_delta < 0 else "flat",
        ),
        StatusKpi(
            label="Pipeline",
            value=f"₹{total_pipeline:,.0f}",
            trend="flat",
        ),
        StatusKpi(
            label="Revenue (7d)",
            value=f"₹{total_revenue:,.0f}",
            trend="flat",
        ),
        StatusKpi(
            label="Spend (7d)",
            value=f"₹{total_spend:,.0f}",
            trend="flat",
        ),
    ]
    health_chips.sort(key=lambda c: c.health_score)
    return kpis, health_chips, scheduled[:12]


async def get_command_center(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    refresh_briefing: bool = False,
) -> CommandCenterResponse:
    client_ids = await client_ids_for_user(db, user)
    names = await _client_name_map(db, client_ids)
    layout = await get_user_layout(db, user["_id"])

    briefing: MorningBriefing = await generate_agency_morning_briefing(
        db,
        team_id=user["teamId"],
        user=user,
        force=refresh_briefing,
    )

    attention = await build_attention_queue(
        db, client_ids=client_ids, names=names, layout=layout
    )
    suggestions = await build_proactive_suggestions(db, client_ids=client_ids, names=names)
    kpis, health, scheduled = await build_status_row(db, client_ids, names)

    return CommandCenterResponse(
        briefing=briefing,
        attention=attention,
        suggestions=suggestions,
        kpis=kpis,
        clientHealth=health,
        scheduledToday=scheduled,
        layout=layout,
        role=user.get("role", "member"),
        clientCount=len(client_ids),
        generatedAt=utc_now(),
    )
