"""SEO rank tracking job."""

from __future__ import annotations

import random
from datetime import date

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now


async def refresh_keyword_ranks(db: AsyncIOMotorDatabase, *, client_id: str | None = None) -> int:
    """Update ranks for tracked keywords (mock SERP positions with history)."""
    query: dict = {}
    if client_id:
        from app.utils.crud import parse_object_id

        query["clientId"] = parse_object_id(client_id)

    today = date.today()
    count = 0
    async for doc in db.seo_keywords.find(query):
        old_rank = doc.get("rank") or random.randint(8, 40)
        delta = random.randint(-3, 3)
        new_rank = max(1, min(100, old_rank + delta))
        change = old_rank - new_rank

        history = doc.get("history") or []
        history.append({"date": today.isoformat(), "rank": new_rank})
        history = history[-30:]

        await db.seo_keywords.update_one(
            {"_id": doc["_id"]},
            {
                "$set": {
                    "rank": new_rank,
                    "change": change,
                    "history": history,
                    "updatedAt": utc_now(),
                }
            },
        )
        count += 1
    return count


async def run_seo_rank_job(db: AsyncIOMotorDatabase) -> dict[str, int]:
    updated = await refresh_keyword_ranks(db)
    return {"keywordsUpdated": updated}
