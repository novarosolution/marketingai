"""Multi-touch attribution: first-touch, last-touch, linear."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Literal

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import parse_object_id

AttributionModel = Literal["first", "last", "linear"]


async def record_touch(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    channel: str,
    source: str = "",
    medium: str = "",
    campaign: str = "",
    session_id: str = "",
    contact_id: str | None = None,
    touch_type: str = "click",
) -> None:
    client_oid = parse_object_id(client_id)
    doc: dict[str, Any] = {
        "clientId": client_oid,
        "channel": channel,
        "source": source or channel,
        "medium": medium,
        "campaign": campaign,
        "sessionId": session_id,
        "touchType": touch_type,
        "at": utc_now(),
    }
    if contact_id:
        doc["contactId"] = parse_object_id(contact_id)
    await db.attribution_touches.insert_one(doc)


async def record_conversion(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str | None = None,
    session_id: str = "",
    value: float = 0,
    touch_ids: list[str] | None = None,
) -> str:
    client_oid = parse_object_id(client_id)
    touches: list[Any] = []
    if touch_ids:
        oids = [parse_object_id(t) for t in touch_ids]
        touches = await db.attribution_touches.find({"_id": {"$in": oids}}).to_list(50)
    elif contact_id:
        touches = (
            await db.attribution_touches.find({"clientId": client_oid, "contactId": parse_object_id(contact_id)})
            .sort("at", 1)
            .to_list(50)
        )
    elif session_id:
        touches = (
            await db.attribution_touches.find({"clientId": client_oid, "sessionId": session_id})
            .sort("at", 1)
            .to_list(50)
        )

    result = await db.attribution_conversions.insert_one(
        {
            "clientId": client_oid,
            "contactId": parse_object_id(contact_id) if contact_id else None,
            "sessionId": session_id,
            "value": value,
            "touchIds": [t["_id"] for t in touches],
            "convertedAt": utc_now(),
        }
    )
    return str(result.inserted_id)


def _credit_touches(
    touches: list[dict],
    model: AttributionModel,
    value: float,
) -> list[tuple[str, str, float]]:
    if not touches:
        return [("direct", "direct", value)]

    if model == "first":
        t = touches[0]
        return [(t.get("channel", "unknown"), t.get("source", ""), value)]

    if model == "last":
        t = touches[-1]
        return [(t.get("channel", "unknown"), t.get("source", ""), value)]

    # linear
    share = value / len(touches)
    return [(t.get("channel", "unknown"), t.get("source", ""), share) for t in touches]


async def compute_attribution(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    model: AttributionModel = "linear",
    days: int = 30,
) -> dict[str, Any]:
    client_oid = parse_object_id(client_id)
    since = date.today() - timedelta(days=days)

    conversions = await db.attribution_conversions.find(
        {"clientId": client_oid, "convertedAt": {"$gte": since.isoformat()}}
    ).to_list(2000)

    # Also include conversions from date string stored as datetime
    if not conversions:
        since_dt = utc_now() - timedelta(days=days)
        conversions = await db.attribution_conversions.find(
            {"clientId": client_oid, "convertedAt": {"$gte": since_dt}}
        ).to_list(2000)

    credit_map: dict[tuple[str, str], dict[str, float]] = defaultdict(
        lambda: {"credit": 0.0, "conversions": 0.0, "revenue": 0.0}
    )
    total_conv = 0
    total_rev = 0.0

    for conv in conversions:
        value = float(conv.get("value") or 1)
        total_conv += 1
        total_rev += value

        touch_ids = conv.get("touchIds") or []
        touches = []
        if touch_ids:
            touches = await db.attribution_touches.find({"_id": {"$in": touch_ids}}).sort("at", 1).to_list(50)

        for channel, source, credit in _credit_touches(touches, model, value):
            key = (channel, source)
            credit_map[key]["credit"] += credit
            credit_map[key]["conversions"] += credit / max(value, 1)
            credit_map[key]["revenue"] += credit if model != "linear" else credit

    credits = sorted(
        [
            {
                "channel": k[0],
                "source": k[1],
                "credit": round(v["credit"], 2),
                "conversions": round(v["conversions"], 2),
                "revenue": round(v["revenue"], 2),
            }
            for k, v in credit_map.items()
        ],
        key=lambda x: x["credit"],
        reverse=True,
    )

    return {
        "clientId": client_id,
        "model": model,
        "range": f"{days}d",
        "credits": credits,
        "totalConversions": total_conv,
        "totalRevenue": round(total_rev, 2),
    }
