"""Founder command center — all clients with operational health signals."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.agency_overview import _client_mrr, _health_score
from app.services.analytics import get_overview
from app.services.client_access import sub_account_ids_for_team
from app.services.client_health_signals import last_activity_at
from app.services.predictions.engine import compute_churn_signals
from app.services.team_feed import get_founder_team_feed


async def get_founder_dashboard(
    db: AsyncIOMotorDatabase,
    team_id,
    *,
    range_key: str = "30d",
) -> dict:
    sub_ids = await sub_account_ids_for_team(db, team_id)
    clients = await db.clients.find({"subAccountId": {"$in": sub_ids}}).sort("name", 1).to_list(500)

    sub_names: dict[str, str] = {}
    async for sub in db.sub_accounts.find({"_id": {"$in": sub_ids}}, {"name": 1}):
        sub_names[str(sub["_id"])] = sub.get("name", "")

    rows: list[dict] = []
    total_active_deals = 0
    total_pipeline = 0.0
    total_overdue = 0
    total_pending_approvals = 0

    for client in clients:
        cid = str(client["_id"])
        cid_oid = client["_id"]
        overview = await get_overview(db, cid, range_key)  # type: ignore[arg-type]
        kpis = overview["kpis"]
        deltas = overview["deltas"]
        spend = float(kpis.get("spend", 0))
        leads = int(kpis.get("leads", 0))
        roas = float(kpis.get("roas", 0))
        conv = float(kpis.get("conversionRate", 0))
        budget = float(kpis.get("budget", 0)) or 1
        spend_ratio = spend / budget if budget else 0
        mrr = await _client_mrr(db, cid)

        health = _health_score(
            roas=roas,
            leads_delta=deltas.get("leads"),
            conversion_rate=conv,
            spend_vs_budget=spend_ratio,
        )

        open_deals = await db.deals.find({"clientId": cid_oid, "status": "open"}).to_list(500)
        active_deals = len(open_deals)
        pipeline_value = sum(float(d.get("value", 0) or 0) for d in open_deals)
        overdue_invoices = await db.invoices.count_documents(
            {"clientId": cid_oid, "status": "overdue"}
        )
        pending_approvals = await db.approval_requests.count_documents(
            {"clientId": cid_oid, "status": "pending"}
        )

        total_active_deals += active_deals
        total_pipeline += pipeline_value
        total_overdue += overdue_invoices
        total_pending_approvals += pending_approvals

        last_activity = await last_activity_at(db, cid)
        sub_id = str(client.get("subAccountId", ""))
        churn = await compute_churn_signals(db, cid, range_key=range_key)

        rows.append(
            {
                "clientId": cid,
                "name": client.get("name", ""),
                "status": client.get("status", "active"),
                "subAccountId": sub_id,
                "subAccountName": sub_names.get(sub_id, ""),
                "spend": spend,
                "leads": leads,
                "mrr": mrr,
                "healthScore": health,
                "roas": roas,
                "activeDeals": active_deals,
                "pipelineValue": round(pipeline_value, 2),
                "overdueInvoices": overdue_invoices,
                "pendingApprovals": pending_approvals,
                "lastActivityAt": last_activity,
                "churnRiskPct": churn["churnRiskPct"],
                "churnReasons": churn["reasons"][:3],
            }
        )

    rows.sort(key=lambda r: (-r["healthScore"], r["name"]))

    health_scores = [r["healthScore"] for r in rows]
    recent_activity = await get_founder_team_feed(db, team_id, limit=12)

    return {
        "clientCount": len(clients),
        "totalActiveDeals": total_active_deals,
        "totalPipelineValue": round(total_pipeline, 2),
        "totalOverdueInvoices": total_overdue,
        "totalPendingApprovals": total_pending_approvals,
        "avgHealthScore": int(round(sum(health_scores) / len(health_scores))) if health_scores else 0,
        "clients": rows,
        "recentActivity": recent_activity,
    }
