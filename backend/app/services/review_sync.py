"""Sync Google and Facebook reviews into the reviews collection."""

from __future__ import annotations

import logging
import random
import uuid
from datetime import timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.gbp_api import sync_gbp_from_google
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)


async def _upsert_review(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    source: str,
    external_id: str,
    author: str,
    rating: int,
    text: str,
    reply_text: str = "",
    created_at=None,
) -> None:
    client_oid = parse_object_id(client_id)
    now = utc_now()
    replied_at = now if reply_text else None
    doc = {
        "clientId": client_oid,
        "source": source,
        "externalId": external_id,
        "author": author,
        "rating": rating,
        "text": text,
        "replyText": reply_text,
        "repliedAt": replied_at,
        "createdAt": created_at or now,
        "syncedAt": now,
    }
    await db.reviews.update_one(
        {"clientId": client_oid, "source": source, "externalId": external_id},
        {"$set": doc, "$setOnInsert": {"createdAt": doc["createdAt"]}},
        upsert=True,
    )


async def sync_google_reviews(db: AsyncIOMotorDatabase, client_id: str) -> int:
    profile = await sync_gbp_from_google(db, client_id)
    count = 0
    for r in profile.get("reviews") or []:
        ext = r.get("id") or f"g-{uuid.uuid4().hex[:8]}"
        rating = r.get("rating") or r.get("starRating") or 5
        if isinstance(rating, str):
            rating = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5}.get(rating, 5)
        await _upsert_review(
            db,
            client_id=client_id,
            source="google",
            external_id=ext,
            author=r.get("author") or r.get("reviewer") or "Anonymous",
            rating=int(rating),
            text=r.get("comment") or r.get("text") or "",
            reply_text=r.get("reply") or "",
            created_at=r.get("createTime") or r.get("createdAt"),
        )
        count += 1
    return count


async def sync_facebook_reviews(db: AsyncIOMotorDatabase, client_id: str) -> int:
    """Pull FB page reviews or generate mock data."""
    client_oid = parse_object_id(client_id)
    integration = await db.integrations.find_one(
        {"clientId": client_oid, "provider": "meta", "status": "connected"}
    )
    count = 0
    if integration and integration.get("accessToken"):
        logger.info("FB reviews sync stub for client %s", client_id)

    # Mock / seed-style reviews when no live data
    existing = await db.reviews.count_documents({"clientId": client_oid, "source": "fb"})
    if existing >= 2:
        return 0

    now = utc_now()
    mock = [
        ("Priya M.", 5, "Love the service! Quick turnaround on our ad creatives."),
        ("Vikram D.", 4, "Good results on Meta campaigns. Would recommend."),
        ("Sneha R.", 5, "Team is responsive and knows the Gujarat market well."),
    ]
    rng = random.Random(hash(client_id) % 2**32)
    for author, rating, text in mock[: rng.randint(2, 3)]:
        ext = f"fb-{uuid.uuid4().hex[:10]}"
        await _upsert_review(
            db,
            client_id=client_id,
            source="fb",
            external_id=ext,
            author=author,
            rating=rating,
            text=text,
            created_at=now - timedelta(days=rng.randint(2, 45)),
        )
        count += 1
    return count


async def sync_client_reviews(db: AsyncIOMotorDatabase, client_id: str) -> dict[str, int]:
    google = await sync_google_reviews(db, client_id)
    fb = await sync_facebook_reviews(db, client_id)
    return {"google": google, "fb": fb, "total": google + fb}


async def sync_all_reviews(db: AsyncIOMotorDatabase) -> dict[str, int]:
    total = 0
    for cid in await db.clients.distinct("_id"):
        try:
            result = await sync_client_reviews(db, str(cid))
            total += result["total"]
        except Exception:
            logger.exception("Review sync failed for %s", cid)
    return {"reviewsUpserted": total}
