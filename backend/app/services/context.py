"""Shared helpers for loading client and metrics context into AI prompts."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id


async def get_client_doc(db: AsyncIOMotorDatabase, client_id: str) -> dict[str, Any]:
    doc = await db.clients.find_one({"_id": parse_object_id(client_id, "clientId")})
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client not found",
        )
    return doc


def format_client_context(client: dict[str, Any]) -> str:
    contact = client.get("contact", {})
    return (
        f"Client: {client.get('name')} ({client.get('type')}, {client.get('industry')})\n"
        f"Status: {client.get('status')}\n"
        f"Brand notes: {client.get('brandNotes', '')}\n"
        f"Contact: {contact.get('email', '')}, WhatsApp {contact.get('whatsapp', '')}"
    )


async def summarize_client_metrics(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    days: int = 30,
) -> str:
    since = (date.today() - timedelta(days=days)).isoformat()
    cursor = db.metrics.find(
        {"clientId": parse_object_id(client_id, "clientId"), "date": {"$gte": since}}
    ).sort("date", -1)

    metrics = await cursor.to_list(500)
    if not metrics:
        return "No recent metrics available for this client."

    totals = {
        "reach": 0,
        "impressions": 0,
        "clicks": 0,
        "leads": 0,
        "conversions": 0,
        "spend": 0.0,
        "revenue": 0.0,
    }
    by_source: dict[str, dict[str, float | int]] = {}

    for row in metrics:
        source = row.get("source", "unknown")
        bucket = by_source.setdefault(
            source,
            {"spend": 0.0, "revenue": 0.0, "leads": 0, "clicks": 0},
        )
        for key in totals:
            value = row.get(key, 0)
            if isinstance(value, (int, float)):
                totals[key] += value
        bucket["spend"] += float(row.get("spend", 0))
        bucket["revenue"] += float(row.get("revenue", 0))
        bucket["leads"] += int(row.get("leads", 0))
        bucket["clicks"] += int(row.get("clicks", 0))

    roas = totals["revenue"] / totals["spend"] if totals["spend"] else 0
    cpl = totals["spend"] / totals["leads"] if totals["leads"] else 0

    lines = [
        f"Metrics summary (last {days} days, {len(metrics)} daily rows):",
        f"- Spend: ₹{totals['spend']:,.0f} | Revenue: ₹{totals['revenue']:,.0f} | ROAS: {roas:.2f}x",
        f"- Leads: {totals['leads']} | Conversions: {totals['conversions']} | CPL: ₹{cpl:,.0f}",
        f"- Reach: {totals['reach']:,} | Clicks: {totals['clicks']:,}",
        "By source:",
    ]
    for source, stats in sorted(by_source.items()):
        src_roas = stats["revenue"] / stats["spend"] if stats["spend"] else 0
        lines.append(
            f"  • {source}: spend ₹{stats['spend']:,.0f}, "
            f"leads {stats['leads']}, ROAS {src_roas:.2f}x"
        )
    return "\n".join(lines)


async def get_default_user_id(db: AsyncIOMotorDatabase) -> ObjectId:
    user = await db.users.find_one({}, sort=[("createdAt", 1)])
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No users in database — run seed first",
        )
    return user["_id"]
