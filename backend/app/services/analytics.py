"""Analytics aggregation from metrics collection (live + seeded fallback)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Literal

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id

RangeKey = Literal["7d", "30d", "90d", "6m"]


def parse_range(range_key: RangeKey) -> tuple[date, date, date, date]:
    """Return (current_start, current_end, prev_start, prev_end)."""
    end = date.today()
    days_map = {"7d": 7, "30d": 30, "90d": 90, "6m": 180}
    days = days_map.get(range_key, 30)
    current_start = end - timedelta(days=days - 1)
    prev_end = current_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=days - 1)
    return current_start, end, prev_start, prev_end


async def load_metrics(
    db: AsyncIOMotorDatabase,
    client_oid: ObjectId,
    start: date,
    end: date,
) -> list[dict[str, Any]]:
    """Load metrics from DB — includes seeded data when integrations aren't connected."""
    cursor = db.metrics.find(
        {
            "clientId": client_oid,
            "date": {"$gte": start.isoformat(), "$lte": end.isoformat()},
        }
    )
    return await cursor.to_list(5000)


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, float | int]:
    totals = {
        "reach": 0,
        "impressions": 0,
        "clicks": 0,
        "leads": 0,
        "conversions": 0,
        "spend": 0.0,
        "revenue": 0.0,
    }
    for row in rows:
        for key in totals:
            totals[key] += row.get(key, 0) or 0
    return totals


def _delta(current: float, previous: float) -> float | None:
    if previous == 0:
        return None if current == 0 else 100.0
    return round(((current - previous) / previous) * 100, 1)


async def get_overview(
    db: AsyncIOMotorDatabase,
    client_id: str,
    range_key: RangeKey,
) -> dict[str, Any]:
    client_oid = parse_object_id(client_id, "clientId")
    cur_start, cur_end, prev_start, prev_end = parse_range(range_key)

    current_rows = await load_metrics(db, client_oid, cur_start, cur_end)
    previous_rows = await load_metrics(db, client_oid, prev_start, prev_end)

    cur = _aggregate(current_rows)
    prev = _aggregate(previous_rows)

    roas = cur["revenue"] / cur["spend"] if cur["spend"] else 0.0
    prev_roas = prev["revenue"] / prev["spend"] if prev["spend"] else 0.0
    conv_rate = (cur["conversions"] / cur["clicks"] * 100) if cur["clicks"] else 0.0
    prev_conv = (prev["conversions"] / prev["clicks"] * 100) if prev["clicks"] else 0.0

    campaigns = await db.campaigns.find(
        {"clientId": client_oid, "status": {"$in": ["live", "optimizing"]}}
    ).to_list(100)
    budget = sum(c.get("budget", 0) for c in campaigns)

    connected = await db.integrations.count_documents(
        {"clientId": client_oid, "status": "connected"}
    )

    return {
        "clientId": client_id,
        "range": range_key,
        "dataSource": "live" if connected else "seeded",
        "kpis": {
            "roas": round(roas, 2),
            "leads": int(cur["leads"]),
            "conversions": int(cur["conversions"]),
            "conversionRate": round(conv_rate, 2),
            "spend": round(cur["spend"], 2),
            "revenue": round(cur["revenue"], 2),
            "budget": round(budget, 2),
            "spendVsBudget": round((cur["spend"] / budget * 100) if budget else 0, 1),
        },
        "deltas": {
            "roas": _delta(roas, prev_roas),
            "leads": _delta(cur["leads"], prev["leads"]),
            "conversionRate": _delta(conv_rate, prev_conv),
            "spend": _delta(cur["spend"], prev["spend"]),
            "revenue": _delta(cur["revenue"], prev["revenue"]),
        },
    }


def _build_timeseries(
    rows: list[dict[str, Any]],
    metric: str,
) -> list[dict[str, float | str]]:
    by_date: dict[str, dict[str, float | int]] = {}
    for row in rows:
        day = row["date"]
        bucket = by_date.setdefault(
            day,
            {
                "spend": 0.0,
                "revenue": 0.0,
                "leads": 0,
                "conversions": 0,
                "clicks": 0,
                "impressions": 0,
                "reach": 0,
            },
        )
        for k in bucket:
            if k in ("spend", "revenue"):
                bucket[k] += float(row.get(k, 0) or 0)
            else:
                bucket[k] += int(row.get(k, 0) or 0)

    series = []
    for day in sorted(by_date.keys()):
        vals = by_date[day]
        value = vals[metric] if metric != "roas" else (
            vals["revenue"] / vals["spend"] if vals["spend"] else 0
        )
        series.append({"date": day, "value": round(float(value), 2)})
    return series


async def get_timeseries(
    db: AsyncIOMotorDatabase,
    client_id: str,
    metric: str,
    range_key: RangeKey,
    *,
    include_prior: bool = False,
) -> dict[str, Any]:
    client_oid = parse_object_id(client_id, "clientId")
    start, end, prev_start, prev_end = parse_range(range_key)
    rows = await load_metrics(db, client_oid, start, end)

    allowed = {
        "spend",
        "revenue",
        "leads",
        "conversions",
        "clicks",
        "impressions",
        "reach",
        "roas",
    }
    if metric not in allowed:
        metric = "spend"

    series = _build_timeseries(rows, metric)
    result: dict[str, Any] = {
        "clientId": client_id,
        "metric": metric,
        "range": range_key,
        "series": series,
    }
    if include_prior:
        prior_rows = await load_metrics(db, client_oid, prev_start, prev_end)
        result["priorSeries"] = _build_timeseries(prior_rows, metric)
    return result


async def get_channels(
    db: AsyncIOMotorDatabase,
    client_id: str,
    range_key: RangeKey,
) -> dict[str, Any]:
    client_oid = parse_object_id(client_id, "clientId")
    start, end, _, _ = parse_range(range_key)
    rows = await load_metrics(db, client_oid, start, end)

    by_source: dict[str, dict[str, float | int]] = {}
    for row in rows:
        src = row.get("source", "unknown")
        bucket = by_source.setdefault(
            src, {"spend": 0.0, "revenue": 0.0, "leads": 0, "conversions": 0}
        )
        bucket["spend"] += float(row.get("spend", 0) or 0)
        bucket["revenue"] += float(row.get("revenue", 0) or 0)
        bucket["leads"] += int(row.get("leads", 0) or 0)
        bucket["conversions"] += int(row.get("conversions", 0) or 0)

    channels = []
    for src, stats in sorted(by_source.items()):
        roi = stats["revenue"] / stats["spend"] if stats["spend"] else 0
        channels.append(
            {
                "channel": src,
                "spend": round(stats["spend"], 2),
                "revenue": round(stats["revenue"], 2),
                "leads": int(stats["leads"]),
                "conversions": int(stats["conversions"]),
                "roas": round(roi, 2),
            }
        )

    return {"clientId": client_id, "range": range_key, "channels": channels}


async def get_funnel(
    db: AsyncIOMotorDatabase,
    client_id: str,
    range_key: RangeKey,
) -> dict[str, Any]:
    client_oid = parse_object_id(client_id, "clientId")
    start, end, _, _ = parse_range(range_key)
    rows = await load_metrics(db, client_oid, start, end)
    totals = _aggregate(rows)

    stages = [
        {"stage": "Reach", "value": int(totals["reach"])},
        {"stage": "Impressions", "value": int(totals["impressions"])},
        {"stage": "Clicks", "value": int(totals["clicks"])},
        {"stage": "Leads", "value": int(totals["leads"])},
        {"stage": "Customers", "value": int(totals["conversions"])},
    ]
    top = stages[0]["value"] or 1
    for stage in stages:
        stage["rate"] = round(stage["value"] / top * 100, 1)

    return {"clientId": client_id, "range": range_key, "funnel": stages}


async def get_sources(
    db: AsyncIOMotorDatabase,
    client_id: str,
    range_key: RangeKey,
) -> dict[str, Any]:
    client_oid = parse_object_id(client_id, "clientId")
    start, end, _, _ = parse_range(range_key)
    rows = await load_metrics(db, client_oid, start, end)

    by_source: dict[str, int] = {}
    for row in rows:
        src = row.get("source", "unknown")
        by_source[src] = by_source.get(src, 0) + int(row.get("clicks", 0) or 0)

    total = sum(by_source.values()) or 1
    sources = [
        {
            "source": src,
            "clicks": clicks,
            "share": round(clicks / total * 100, 1),
        }
        for src, clicks in sorted(by_source.items(), key=lambda x: -x[1])
    ]

    return {"clientId": client_id, "range": range_key, "sources": sources}


async def get_crm_summary(
    db: AsyncIOMotorDatabase,
    client_id: str,
) -> dict[str, Any]:
    """CRM counts for dashboard KPIs — MQL/SQL, open deals, pipeline value, approvals."""
    client_oid = parse_object_id(client_id, "clientId")
    mql = await db.contacts.count_documents({"clientId": client_oid, "lifecycleStage": "mql"})
    sql = await db.contacts.count_documents({"clientId": client_oid, "lifecycleStage": "sql"})
    open_deals = await db.deals.find({"clientId": client_oid, "status": "open"}).to_list(500)
    pipeline_value = sum(float(d.get("value", 0) or 0) for d in open_deals)
    pending = await db.approval_requests.count_documents(
        {"clientId": client_oid, "status": "pending"}
    )
    return {
        "clientId": client_id,
        "mqlCount": mql,
        "sqlCount": sql,
        "openDeals": len(open_deals),
        "pipelineValue": round(pipeline_value, 2),
        "pendingApprovals": pending,
    }
