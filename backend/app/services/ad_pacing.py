"""Budget pacing calculations and alert generation."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import parse_object_id


def compute_pacing(
    *,
    daily_budget: float,
    spend: float,
    start_date: date | str | None,
    end_date: date | str | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Return pacing metrics for a campaign or ad set."""
    today = today or date.today()
    if isinstance(start_date, str):
        start_date = date.fromisoformat(start_date[:10])
    if isinstance(end_date, str) and end_date:
        end_date = date.fromisoformat(end_date[:10])

    if not daily_budget or daily_budget <= 0:
        return {
            "expectedSpend": 0,
            "actualSpend": spend,
            "pacingPct": 0,
            "status": "no_budget",
            "daysElapsed": 0,
            "daysRemaining": 0,
        }

    start = start_date or today.replace(day=1)
    end = end_date or today
    days_elapsed = max(1, (min(today, end) - start).days + 1)
    days_total = max(days_elapsed, (end - start).days + 1)
    days_remaining = max(0, (end - today).days)

    expected = daily_budget * days_elapsed
    pacing_pct = round((spend / expected * 100) if expected else 0, 1)

    if pacing_pct > 115:
        status = "overspending"
    elif pacing_pct < 75:
        status = "underspending"
    else:
        status = "on_track"

    return {
        "expectedSpend": round(expected, 2),
        "actualSpend": round(spend, 2),
        "pacingPct": pacing_pct,
        "status": status,
        "daysElapsed": days_elapsed,
        "daysRemaining": days_remaining,
        "daysTotal": days_total,
        "dailyBudget": daily_budget,
    }


async def list_pacing_alerts(
    db: AsyncIOMotorDatabase,
    client_id: str,
) -> list[dict[str, Any]]:
    """Return campaigns/ad sets with off-track pacing."""
    client_oid = parse_object_id(client_id)
    alerts: list[dict[str, Any]] = []

    campaigns = await db.ad_campaigns.find({"clientId": client_oid, "status": "active"}).to_list(200)
    for camp in campaigns:
        pacing = compute_pacing(
            daily_budget=camp.get("dailyBudget", 0),
            spend=camp.get("spend", 0),
            start_date=camp.get("startDate"),
            end_date=camp.get("endDate"),
        )
        if pacing["status"] in ("overspending", "underspending"):
            alerts.append(
                {
                    "entityType": "campaign",
                    "entityId": str(camp["_id"]),
                    "name": camp.get("name", ""),
                    "pacing": pacing,
                    "severity": "warn" if pacing["status"] == "underspending" else "act",
                    "message": (
                        f"Campaign '{camp.get('name')}' is {pacing['status'].replace('_', ' ')} "
                        f"at {pacing['pacingPct']}% of expected spend (₹{pacing['actualSpend']:,.0f} "
                        f"vs ₹{pacing['expectedSpend']:,.0f})."
                    ),
                }
            )

    ad_sets = await db.ad_sets.find({"clientId": client_oid, "status": "active"}).to_list(500)
    for ad_set in ad_sets:
        pacing = compute_pacing(
            daily_budget=ad_set.get("dailyBudget", 0),
            spend=ad_set.get("spend", 0),
            start_date=date.today().replace(day=1).isoformat(),
        )
        if pacing["status"] == "overspending" and ad_set.get("roas", 0) < 1.5:
            alerts.append(
                {
                    "entityType": "ad_set",
                    "entityId": str(ad_set["_id"]),
                    "name": ad_set.get("name", ""),
                    "pacing": pacing,
                    "severity": "act",
                    "message": (
                        f"Ad set '{ad_set.get('name')}' is overspending with low ROAS "
                        f"({ad_set.get('roas', 0):.1f}x). Consider pausing or reducing budget."
                    ),
                }
            )

    return alerts


async def create_pacing_insights(db: AsyncIOMotorDatabase, client_id: str) -> int:
    """Write pacing alerts as pending insights (deduped by entity)."""
    alerts = await list_pacing_alerts(db, client_id)
    client_oid = parse_object_id(client_id)
    now = utc_now()
    created = 0

    for alert in alerts:
        entity_id = alert["entityId"]
        existing = await db.insights.find_one(
            {
                "clientId": client_oid,
                "category": "pacing",
                "action.targetId": entity_id,
                "approval.status": {"$in": ["none", "pending", "approved"]},
                "execution.status": {"$ne": "done"},
            }
        )
        if existing:
            continue

        await db.insights.insert_one(
            {
                "clientId": client_oid,
                "type": alert["severity"],
                "text": alert["message"],
                "category": "pacing",
                "sourceMetricIds": [],
                "action": {
                    "kind": "budget" if alert["pacing"]["status"] == "overspending" else "shift",
                    "targetType": alert["entityType"],
                    "targetId": entity_id,
                    "payload": {"pacingPct": alert["pacing"]["pacingPct"]},
                },
                "approval": {"status": "pending"},
                "execution": {"status": "none"},
                "createdAt": now,
            }
        )
        created += 1

    return created
