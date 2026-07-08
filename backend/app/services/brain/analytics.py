"""Brain Analytics & ROI — time-series, acceptance, latency, gaps, per-client."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import parse_object_id

RangeKey = Literal["7d", "30d", "90d", "6m"]
SAVINGS_INR_PER_BRAIN_HIT = 0.45


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def parse_analytics_range(range_key: str) -> tuple[datetime, datetime, int]:
    """Return (start_dt, end_dt, bucket_days) inclusive of today."""
    end = utc_now().replace(hour=23, minute=59, second=59, microsecond=999999)
    days_map = {"7d": 7, "30d": 30, "90d": 90, "6m": 180}
    bucket_map = {"7d": 1, "30d": 1, "90d": 7, "6m": 7}
    days = days_map.get(range_key, 30)
    bucket = bucket_map.get(range_key, 1)
    start = (end - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return start, end, bucket


def _interaction_match(
    doc: dict,
    *,
    team_oid,
    start: datetime,
    end: datetime,
    client_id: str | None,
) -> bool:
    if doc.get("teamId") != team_oid:
        return False
    created = doc.get("createdAt")
    if not isinstance(created, datetime):
        return False
    if created < start or created > end:
        return False
    if client_id:
        cid = doc.get("clientId")
        if cid is None or str(cid) != str(parse_object_id(client_id)):
            return False
    return True


async def _load_interactions(
    db: AsyncIOMotorDatabase,
    *,
    team_oid,
    start: datetime,
    end: datetime,
    client_id: str | None,
) -> list[dict]:
    filt: dict[str, Any] = {"teamId": team_oid, "createdAt": {"$gte": start, "$lte": end}}
    if client_id:
        filt["clientId"] = parse_object_id(client_id)
    cursor = db.brain_interactions.find(filt)
    docs = await cursor.to_list(50000)
    return docs


def _group_acceptance(interactions: list[dict], key_fn) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for doc in interactions:
        action = doc.get("userAction", "none")
        if action not in ("accepted", "edited", "rejected", "discarded"):
            continue
        key = key_fn(doc)
        if not key:
            continue
        bucket = buckets.setdefault(
            key,
            {"accepted": 0, "rejected": 0, "edited": 0, "total": 0, "meta": doc},
        )
        bucket["total"] += 1
        if action in ("accepted", "edited"):
            bucket["accepted"] += 1
        if action in ("rejected", "discarded"):
            bucket["rejected"] += 1
        if action == "edited":
            bucket["edited"] += 1

    out: list[dict[str, Any]] = []
    for key, b in buckets.items():
        total = b["total"]
        meta = b["meta"]
        out.append(
            {
                "feature": meta.get("feature") or "generic",
                "provider": meta.get("provider") or "unknown",
                "model": meta.get("model") or "",
                "accepted": b["accepted"],
                "rejected": b["rejected"],
                "edited": b["edited"],
                "total": total,
                "acceptanceRate": round(b["accepted"] / total, 3) if total else 0.0,
                "_groupKey": key,
            }
        )
    out.sort(key=lambda r: r["total"], reverse=True)
    return out


def _latency_by_source(interactions: list[dict]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for doc in interactions:
        route = doc.get("route") or "premium"
        provider = doc.get("provider") or "unknown"
        source = "novaro_brain" if route == "brain" else provider
        lat = int(doc.get("latencyMs") or 0)
        b = buckets.setdefault(source, {"source": source, "route": route, "sum": 0, "count": 0})
        b["sum"] += lat
        b["count"] += 1
    rows = []
    for b in buckets.values():
        count = b["count"]
        rows.append(
            {
                "source": b["source"],
                "route": b["route"],
                "avgLatencyMs": round(b["sum"] / count, 1) if count else 0.0,
                "count": count,
            }
        )
    rows.sort(key=lambda r: r["count"], reverse=True)
    return rows


def _knowledge_gaps(interactions: list[dict], limit: int = 12) -> list[dict[str, Any]]:
    total = len(interactions) or 1
    by_feature: dict[str, int] = {}
    for doc in interactions:
        if doc.get("route") == "brain":
            continue
        feat = doc.get("feature") or "generic"
        by_feature[feat] = by_feature.get(feat, 0) + 1
    rows = [
        {
            "feature": feat,
            "escalations": count,
            "escalationPct": round(count / total * 100, 1),
        }
        for feat, count in by_feature.items()
    ]
    rows.sort(key=lambda r: r["escalations"], reverse=True)
    return rows[:limit]


async def _knowledge_count(
    db: AsyncIOMotorDatabase,
    team_oid,
    *,
    as_of: datetime | None = None,
    client_id: str | None = None,
) -> int:
    filt: dict[str, Any] = {"teamId": team_oid, "status": {"$ne": "deleted"}}
    if as_of:
        filt["createdAt"] = {"$lte": as_of}
    if client_id:
        filt["$or"] = [
            {"clientId": parse_object_id(client_id)},
            {"clientId": None},
        ]
    return await db.brain_knowledge.count_documents(filt)


async def _client_names(db: AsyncIOMotorDatabase, team_oid) -> dict[str, str]:
    cursor = db.clients.find({"teamId": team_oid})
    docs = await cursor.to_list(500)
    return {str(d["_id"]): d.get("name", "Client") for d in docs}


async def brain_analytics(
    db: AsyncIOMotorDatabase,
    team_id,
    *,
    range_key: str = "30d",
    client_id: str | None = None,
) -> dict[str, Any]:
    team_oid = parse_object_id(team_id)
    start, end, bucket_days = parse_analytics_range(range_key)
    interactions = await _load_interactions(
        db, team_oid=team_oid, start=start, end=end, client_id=client_id
    )

    total = len(interactions)
    brain_hits = sum(1 for d in interactions if d.get("route") == "brain")
    external = sum(1 for d in interactions if d.get("externalCall"))
    escalated = total - brain_hits
    brain_pct = round(brain_hits / total * 100, 1) if total else 0.0
    escalated_pct = round(escalated / total * 100, 1) if total else 0.0
    knowledge_entries = await _knowledge_count(db, team_oid, client_id=client_id)
    feedback_count = sum(
        1 for d in interactions if d.get("userAction") not in (None, "none", "")
    )

    acceptance_all = _group_acceptance(interactions, lambda d: d.get("feature") or "generic")
    avg_accept = (
        sum(r["acceptanceRate"] for r in acceptance_all) / len(acceptance_all)
        if acceptance_all
        else 0.0
    )

    by_feature = [
        {k: v for k, v in r.items() if k != "_groupKey"}
        for r in _group_acceptance(interactions, lambda d: d.get("feature") or "generic")
    ]
    by_model = []
    for r in _group_acceptance(
        interactions,
        lambda d: f"{d.get('provider') or 'unknown'}::{d.get('model') or ''}",
    ):
        by_model.append(
            {
                "feature": r["feature"],
                "provider": r["provider"],
                "model": r["model"],
                "accepted": r["accepted"],
                "rejected": r["rejected"],
                "edited": r["edited"],
                "total": r["total"],
                "acceptanceRate": r["acceptanceRate"],
            }
        )

    trend: list[dict[str, Any]] = []
    day = start.replace(hour=0, minute=0, second=0, microsecond=0)
    while day <= end:
        bucket_end = min(
            day + timedelta(days=bucket_days) - timedelta(microseconds=1),
            end,
        )
        bucket_ix = [
            d
            for d in interactions
            if day <= _as_utc(d.get("createdAt", day)) <= bucket_end
        ]
        b_total = len(bucket_ix)
        b_brain = sum(1 for d in bucket_ix if d.get("route") == "brain")
        b_pct = round(b_brain / b_total * 100, 1) if b_total else 0.0
        knowledge_as_of = await _knowledge_count(db, team_oid, as_of=bucket_end, client_id=client_id)
        trend.append(
            {
                "date": day.date().isoformat(),
                "knowledgeEntries": knowledge_as_of,
                "brainPct": b_pct,
                "brainAnswered": b_brain,
                "externalEscalated": b_total - b_brain,
                "externalCallsSaved": b_brain,
                "totalInteractions": b_total,
                "estimatedSavingsInr": round(b_brain * SAVINGS_INR_PER_BRAIN_HIT, 2),
            }
        )
        day += timedelta(days=bucket_days)

    client_names = await _client_names(db, team_oid)
    by_client_map: dict[str, dict[str, Any]] = {}
    for doc in interactions:
        cid = str(doc.get("clientId")) if doc.get("clientId") else "team"
        row = by_client_map.setdefault(
            cid,
            {"interactions": 0, "brainHits": 0},
        )
        row["interactions"] += 1
        if doc.get("route") == "brain":
            row["brainHits"] += 1

    by_client: list[dict[str, Any]] = []
    for cid, row in by_client_map.items():
        ix = row["interactions"]
        bh = row["brainHits"]
        if cid == "team":
            k_filt: dict[str, Any] = {
                "teamId": team_oid,
                "status": {"$ne": "deleted"},
                "clientId": None,
            }
        else:
            k_filt = {
                "teamId": team_oid,
                "status": {"$ne": "deleted"},
                "clientId": parse_object_id(cid),
            }
        k_count = await db.brain_knowledge.count_documents(k_filt)
        by_client.append(
            {
                "clientId": None if cid == "team" else cid,
                "clientName": "Team-wide" if cid == "team" else client_names.get(cid, "Client"),
                "interactions": ix,
                "brainPct": round(bh / ix * 100, 1) if ix else 0.0,
                "knowledgeEntries": k_count if cid != "team" else knowledge_entries,
                "estimatedSavingsInr": round(bh * SAVINGS_INR_PER_BRAIN_HIT, 2),
            }
        )
    by_client.sort(key=lambda r: r["interactions"], reverse=True)

    return {
        "range": range_key,
        "dateFrom": start.date().isoformat(),
        "dateTo": end.date().isoformat(),
        "clientId": client_id,
        "summary": {
            "knowledgeEntries": knowledge_entries,
            "brainPct": brain_pct,
            "escalatedPct": escalated_pct,
            "brainAnswered": brain_hits,
            "externalEscalated": escalated,
            "externalCallsSaved": brain_hits,
            "externalCalls": external,
            "estimatedSavingsInr": round(brain_hits * SAVINGS_INR_PER_BRAIN_HIT, 2),
            "avgAcceptanceRate": round(avg_accept * 100, 1),
            "totalInteractions": total,
            "feedbackCount": feedback_count,
        },
        "trend": trend,
        "acceptanceByFeature": by_feature[:20],
        "acceptanceByModel": by_model[:20],
        "latencyBySource": _latency_by_source(interactions),
        "knowledgeGaps": _knowledge_gaps(interactions),
        "byClient": by_client[:30],
    }


def export_analytics_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    summary = data.get("summary") or {}
    w.writerow(["Novaro Brain Analytics Export"])
    w.writerow(["Range", data.get("range"), data.get("dateFrom"), "to", data.get("dateTo")])
    w.writerow(["Client filter", data.get("clientId") or "All"])
    w.writerow([])
    w.writerow(["Summary metric", "Value"])
    for k, v in summary.items():
        w.writerow([k, v])
    w.writerow([])
    w.writerow(["Trend date", "Knowledge entries", "Brain %", "Brain answered", "Escalated", "Saved calls", "Savings INR"])
    for t in data.get("trend") or []:
        w.writerow(
            [
                t.get("date"),
                t.get("knowledgeEntries"),
                t.get("brainPct"),
                t.get("brainAnswered"),
                t.get("externalEscalated"),
                t.get("externalCallsSaved"),
                t.get("estimatedSavingsInr"),
            ]
        )
    w.writerow([])
    w.writerow(["Knowledge gaps — feature", "Escalations", "Escalation %"])
    for g in data.get("knowledgeGaps") or []:
        w.writerow([g.get("feature"), g.get("escalations"), g.get("escalationPct")])
    w.writerow([])
    w.writerow(["Acceptance by feature", "Accepted", "Rejected", "Edited", "Total", "Rate"])
    for r in data.get("acceptanceByFeature") or []:
        w.writerow([r.get("feature"), r.get("accepted"), r.get("rejected"), r.get("edited"), r.get("total"), r.get("acceptanceRate")])
    w.writerow([])
    w.writerow(["Latency source", "Route", "Avg ms", "Count"])
    for r in data.get("latencyBySource") or []:
        w.writerow([r.get("source"), r.get("route"), r.get("avgLatencyMs"), r.get("count")])
    w.writerow([])
    w.writerow(["Client", "Interactions", "Brain %", "Knowledge", "Savings INR"])
    for c in data.get("byClient") or []:
        w.writerow([c.get("clientName"), c.get("interactions"), c.get("brainPct"), c.get("knowledgeEntries"), c.get("estimatedSavingsInr")])
    return buf.getvalue()
