"""Agency rollup: spend, leads, MRR, health score per client."""

from __future__ import annotations

from datetime import timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.analytics import get_overview
from app.services.client_health_signals import last_activity_at
from app.utils.crud import get_doc_or_404, parse_object_id


def _health_score(
    *,
    roas: float,
    leads_delta: float | None,
    conversion_rate: float,
    spend_vs_budget: float,
) -> int:
    score = 50.0
    if roas >= 4:
        score += 20
    elif roas >= 2:
        score += 10
    elif roas < 1:
        score -= 15

    if leads_delta is not None:
        if leads_delta >= 10:
            score += 15
        elif leads_delta >= 0:
            score += 5
        else:
            score -= 10

    if conversion_rate >= 5:
        score += 10
    elif conversion_rate >= 2:
        score += 5

    if 0.5 <= spend_vs_budget <= 1.0:
        score += 5
    elif spend_vs_budget > 1.2:
        score -= 10

    return max(0, min(100, int(round(score))))


async def _client_mrr(db: AsyncIOMotorDatabase, client_id: str) -> float:
    month_start = utc_now() - timedelta(days=30)
    pipeline = [
        {
            "$match": {
                "clientId": parse_object_id(client_id),
                "status": "paid",
                "paidAt": {"$gte": month_start},
            }
        },
        {"$group": {"_id": None, "total": {"$sum": "$amount"}}},
    ]
    rows = await db.invoices.aggregate(pipeline).to_list(1)
    if rows:
        return float(rows[0]["total"])
    overview = await get_overview(db, client_id, "30d")
    return round(float(overview["kpis"].get("revenue", 0)) / 12, 2)


async def get_agency_overview(
    db: AsyncIOMotorDatabase,
    sub_account_id: str,
    *,
    range_key: str = "30d",
) -> dict:
    sub = await get_doc_or_404(db.sub_accounts, sub_account_id)
    clients = await db.clients.find({"subAccountId": parse_object_id(sub_account_id)}).to_list(100)

    rows: list[dict] = []
    total_spend = 0.0
    total_leads = 0
    total_mrr = 0.0
    health_scores: list[int] = []

    for client in clients:
        cid = str(client["_id"])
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
        oid = client["_id"]
        active_deals = await db.deals.count_documents({"clientId": oid, "status": "open"})
        overdue_invoices = await db.invoices.count_documents(
            {"clientId": oid, "status": "overdue"}
        )
        pending_approvals = await db.approval_requests.count_documents(
            {"clientId": oid, "status": "pending"}
        )
        last_activity = await last_activity_at(db, cid)

        health = _health_score(
            roas=roas,
            leads_delta=deltas.get("leads"),
            conversion_rate=conv,
            spend_vs_budget=spend_ratio,
        )
        health_scores.append(health)
        total_spend += spend
        total_leads += leads
        total_mrr += mrr

        rows.append(
            {
                "clientId": cid,
                "name": client.get("name", ""),
                "status": client.get("status", "active"),
                "spend": spend,
                "leads": leads,
                "mrr": mrr,
                "healthScore": health,
                "roas": roas,
                "activeDeals": active_deals,
                "overdueInvoices": overdue_invoices,
                "pendingApprovals": pending_approvals,
                "lastActivityAt": last_activity,
            }
        )

    rows.sort(key=lambda r: r["healthScore"], reverse=True)

    return {
        "subAccountId": sub_account_id,
        "subAccountName": sub.get("name", ""),
        "totalSpend": round(total_spend, 2),
        "totalLeads": total_leads,
        "totalMrr": round(total_mrr, 2),
        "clientCount": len(clients),
        "avgHealthScore": int(round(sum(health_scores) / len(health_scores))) if health_scores else 0,
        "clients": rows,
    }
