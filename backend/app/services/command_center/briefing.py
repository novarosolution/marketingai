"""User layout prefs + agency morning briefing generation."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.command_center import CommandCenterLayout, MorningAction, MorningBriefing
from app.models.common import utc_now
from app.services.analytics import get_overview
from app.services.client_access import client_ids_for_user, sub_account_ids_for_team
from app.services.agency_overview import _health_score
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

BRIEFING_COLL = "agency_briefings"


def _rag(score: int) -> str:
    if score >= 70:
        return "green"
    if score >= 40:
        return "amber"
    return "red"


def _greeting_name(user: dict) -> str:
    name = (user.get("name") or "").strip()
    if name:
        return name.split()[0]
    email = user.get("email") or ""
    return email.split("@")[0].capitalize() if email else "there"


async def get_user_layout(db: AsyncIOMotorDatabase, user_id) -> CommandCenterLayout:
    user = await db.users.find_one({"_id": parse_object_id(user_id)})
    raw = (user or {}).get("commandCenterLayout") or {}
    return CommandCenterLayout.model_validate(raw)


async def save_user_layout(
    db: AsyncIOMotorDatabase,
    user_id,
    layout: CommandCenterLayout,
) -> CommandCenterLayout:
    await db.users.update_one(
        {"_id": parse_object_id(user_id)},
        {"$set": {"commandCenterLayout": layout.model_dump(by_alias=True, mode="json"), "updatedAt": utc_now()}},
    )
    return layout


async def _agency_stats(db: AsyncIOMotorDatabase, team_id, client_ids: list) -> dict:
    """Aggregate cross-client signals for morning briefing."""
    today = date.today()
    yesterday = (today - timedelta(days=1)).isoformat()
    week_ago = (today - timedelta(days=7)).isoformat()

    total_leads = 0
    total_leads_prev = 0
    total_revenue = 0.0
    total_spend = 0.0
    at_risk_deals = 0
    pending_proposals = 0
    overdue_invoices = 0
    unread_messages = 0
    tasks_due = 0
    wins: list[str] = []
    risks: list[str] = []

    client_names: dict[str, str] = {}
    for cid in client_ids[:50]:
        doc = await db.clients.find_one({"_id": cid}, projection={"name": 1})
        if doc:
            client_names[str(cid)] = doc.get("name", "Client")

    for cid in client_ids[:30]:
        cid_str = str(cid)
        cname = client_names.get(cid_str, "Client")
        try:
            overview = await get_overview(db, cid_str, "7d")
            kpis = overview.get("kpis", {})
            deltas = overview.get("deltas", {})
            leads = int(kpis.get("leads") or 0)
            total_leads += leads
            ld = deltas.get("leads")
            if ld is not None and ld >= 15:
                wins.append(f"{cname}: leads up {ld:.0f}% this week")
            elif ld is not None and ld <= -20:
                risks.append(f"{cname}: leads down {abs(ld):.0f}% — review campaigns")
            total_revenue += float(kpis.get("revenue") or 0)
            total_spend += float(kpis.get("spend") or 0)
        except Exception:
            pass

        open_deals = await db.deals.find({"clientId": cid, "status": "open"}).to_list(100)
        for d in open_deals:
            exp = d.get("expectedClose")
            prob = int(d.get("probability") or 0)
            if exp:
                try:
                    exp_d = exp.date() if hasattr(exp, "date") else date.fromisoformat(str(exp)[:10])
                    if exp_d < today and prob < 50:
                        at_risk_deals += 1
                except Exception:
                    pass

        pending_proposals += await db.ai_proposals.count_documents({"clientId": cid, "status": "pending"})
        overdue_invoices += await db.invoices.count_documents({"clientId": cid, "status": "overdue"})
        unread_messages += await db.social_interactions.count_documents(
            {"clientId": cid, "status": "unread"}
        ) + await db.messages.count_documents({"clientId": cid, "status": "unread"})
        tasks_due += await db.tasks.count_documents(
            {
                "clientId": cid,
                "status": {"$ne": "done"},
                "dueDate": {"$lte": today.isoformat()},
            }
        )

    if pending_proposals:
        risks.append(f"{pending_proposals} AI draft(s) awaiting your approval")
    if at_risk_deals:
        risks.append(f"{at_risk_deals} deal(s) past close date with low win probability")
    if overdue_invoices:
        risks.append(f"{overdue_invoices} overdue invoice(s) need follow-up")
    if unread_messages:
        risks.append(f"{unread_messages} unread inbox message(s)")

    leads_delta = None
    if total_leads_prev:
        leads_delta = round((total_leads - total_leads_prev) / total_leads_prev * 100, 1)

    return {
        "clientCount": len(client_ids),
        "totalLeads": total_leads,
        "leadsDelta": leads_delta,
        "totalRevenue": total_revenue,
        "totalSpend": total_spend,
        "atRiskDeals": at_risk_deals,
        "pendingProposals": pending_proposals,
        "overdueInvoices": overdue_invoices,
        "unreadMessages": unread_messages,
        "tasksDue": tasks_due,
        "wins": wins[:5],
        "risks": risks[:6],
        "clientNames": client_names,
    }


async def generate_agency_morning_briefing(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user: dict,
    force: bool = False,
) -> MorningBriefing:
    """Agency-wide morning briefing — memory-aware, data-backed."""
    today = date.today()
    team_oid = parse_object_id(team_id)
    user_id = user["_id"]

    if not force:
        cached = await getattr(db, BRIEFING_COLL).find_one(
            {"teamId": team_oid, "userId": user_id, "briefingDate": today.isoformat()}
        )
        if cached:
            return _doc_to_briefing(cached)

    client_ids = await client_ids_for_user(db, user)
    stats = await _agency_stats(db, team_id, client_ids)

    memory_block = ""
    try:
        from app.services.memory.context import build_memory_context

        memory_block, _ = await build_memory_context(
            db,
            team_id=team_id,
            user_id=user_id,
            query="daily command center morning briefing preferences focus areas",
            client_id=None,
            limit=5,
        )
    except Exception as exc:
        logger.debug("Memory context skipped for briefing: %s", exc)

    first_name = _greeting_name(user)
    hour = datetime.now().hour
    time_greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"

    stats_text = (
        f"Agency snapshot: {stats['clientCount']} clients, "
        f"{stats['totalLeads']} leads (7d), ₹{stats['totalRevenue']:,.0f} revenue, "
        f"₹{stats['totalSpend']:,.0f} spend. "
        f"Pending approvals: {stats['pendingProposals']}. "
        f"At-risk deals: {stats['atRiskDeals']}. "
        f"Overdue invoices: {stats['overdueInvoices']}. "
        f"Unread messages: {stats['unreadMessages']}. "
        f"Tasks due: {stats['tasksDue']}."
    )
    wins_text = "\n".join(f"- {w}" for w in stats["wins"]) or "- Steady week — no major spikes flagged"
    risks_text = "\n".join(f"- {r}" for r in stats["risks"]) or "- No urgent risks detected"

    prompt = f"""Write a concise agency morning command center briefing for {first_name}.

{stats_text}

WINS since yesterday / this week:
{wins_text}

RISKS / needs attention:
{risks_text}

{memory_block or ''}

Return ONLY valid JSON:
{{
  "greeting": "Warm 1-line greeting using their name",
  "summary": "2-3 plain-language sentences on what matters today across ALL clients",
  "topActions": [
    {{"rank":1,"title":"...","detail":"specific next step","clientId":"optional","clientName":"..."}}
  ]
}}
Provide exactly 3 topActions ranked by urgency. Reference real numbers from the snapshot."""

    summary = ""
    greeting = f"{time_greet}, {first_name}."
    top_actions: list[MorningAction] = []

    try:
        from app.services.ai_cascade import cascade_generate_json

        data, _ = await cascade_generate_json(
            db,
            prompt,
            system="You are Novaro AI command center — proactive, concise, India agency context (₹, WhatsApp).",
            max_tokens=900,
            feature="briefing",
            team_id=team_id,
            user_id=user_id,
        )
        greeting = data.get("greeting") or greeting
        summary = data.get("summary") or ""
        for raw in (data.get("topActions") or [])[:3]:
            top_actions.append(MorningAction.model_validate(raw))
    except Exception as exc:
        logger.warning("Briefing AI generation failed, using template: %s", exc)
        summary = (
            f"You have {stats['pendingProposals']} drafts to approve, "
            f"{stats['atRiskDeals']} deals at risk, and {stats['tasksDue']} tasks due today "
            f"across {stats['clientCount']} clients."
        )
        if stats["pendingProposals"]:
            top_actions.append(
                MorningAction(rank=1, title="Review pending AI drafts", detail="Approval-gated sends await your sign-off", href="/")
            )
        if stats["atRiskDeals"]:
            top_actions.append(
                MorningAction(rank=2, title="Rescue at-risk deals", detail=f"{stats['atRiskDeals']} deals need attention", href="/deals")
            )
        if stats["tasksDue"]:
            top_actions.append(
                MorningAction(rank=3, title="Clear due tasks", detail=f"{stats['tasksDue']} tasks overdue or due today", href="/tasks")
            )

    briefing = MorningBriefing(
        greeting=greeting,
        summary=summary,
        wins=stats["wins"],
        risks=stats["risks"],
        topActions=top_actions[:3],
        briefingDate=today.isoformat(),
        generatedAt=utc_now(),
        refreshed=force,
    )

    doc = {
        "teamId": team_oid,
        "userId": user_id,
        "briefingDate": today.isoformat(),
        **briefing.model_dump(by_alias=True, mode="json"),
        "createdAt": utc_now(),
    }
    coll = getattr(db, BRIEFING_COLL)
    filt = {"teamId": team_oid, "userId": user_id, "briefingDate": today.isoformat()}
    if await coll.find_one(filt):
        await coll.update_one(filt, {"$set": doc})
    else:
        await coll.insert_one(doc)
    return briefing


def _doc_to_briefing(doc: dict) -> MorningBriefing:
    return MorningBriefing(
        greeting=doc.get("greeting", ""),
        summary=doc.get("summary", ""),
        wins=doc.get("wins", []),
        risks=doc.get("risks", []),
        topActions=[MorningAction.model_validate(a) for a in doc.get("topActions", [])],
        briefingDate=doc.get("briefingDate", ""),
        generatedAt=doc.get("generatedAt"),
        refreshed=doc.get("refreshed", False),
    )


async def run_agency_briefings_for_team(db: AsyncIOMotorDatabase) -> dict:
    """7AM job — generate agency briefing for each active user."""
    count = 0
    async for user in db.users.find({"role": {"$in": ["founder", "manager", "member"]}}):
        try:
            await generate_agency_morning_briefing(
                db, team_id=user["teamId"], user=user, force=False
            )
            count += 1
        except Exception:
            pass
    return {"agencyBriefings": count}
