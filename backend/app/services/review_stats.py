"""Review inbox stats and rating trend."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id


async def get_review_stats(db: AsyncIOMotorDatabase, client_id: str, *, days: int = 90) -> dict:
    client_oid = parse_object_id(client_id)
    reviews = await db.reviews.find({"clientId": client_oid}).sort("createdAt", -1).to_list(500)

    total = len(reviews)
    unreplied = sum(1 for r in reviews if not r.get("repliedAt"))
    avg = sum(r.get("rating", 0) for r in reviews) / total if total else 0.0

    by_source: dict[str, int] = defaultdict(int)
    for r in reviews:
        by_source[r.get("source", "google")] += 1

    since = date.today() - timedelta(days=days)
    buckets: dict[str, list[int]] = defaultdict(list)
    for r in reviews:
        created = r.get("createdAt")
        if not created:
            continue
        day = created.date() if hasattr(created, "date") else date.fromisoformat(str(created)[:10])
        if day >= since:
            buckets[day.isoformat()].append(int(r.get("rating", 0)))

    trend = [
        {
            "date": d,
            "avgRating": round(sum(ratings) / len(ratings), 2),
            "count": len(ratings),
        }
        for d, ratings in sorted(buckets.items())
    ]

    return {
        "clientId": client_id,
        "avgRating": round(avg, 2),
        "total": total,
        "unreplied": unreplied,
        "bySource": dict(by_source),
        "trend": trend,
    }
