"""Flow C — content calendar ↔ social publish pipeline."""

from __future__ import annotations

from datetime import timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import get_doc_or_404, parse_object_id

PLATFORM_MAP = {"ig": "ig", "fb": "fb", "wa": "wa", "google": "google", "linkedin": "linkedin"}


async def promote_content_to_social(
    db: AsyncIOMotorDatabase,
    *,
    content_id: str,
) -> str:
    """Copy a scheduled content item into social_posts for approval + auto-publish."""
    content = await get_doc_or_404(db.content, content_id)
    client_id = content["clientId"]
    platform = PLATFORM_MAP.get(content.get("platform", "ig"), "ig")

    accounts = (
        await db.social_accounts.find({"clientId": client_id, "platform": platform})
        .limit(3)
        .to_list(3)
    )
    account_ids = [a["_id"] for a in accounts]

    scheduled_at = content.get("scheduledAt")
    if not scheduled_at:
        scheduled_at = utc_now() + timedelta(hours=1)

    now = utc_now()
    post_doc = {
        "clientId": client_id,
        "contentId": content["_id"],
        "platform": platform,
        "accountIds": account_ids,
        "content": content.get("caption") or content.get("idea", ""),
        "media": [],
        "status": "scheduled",
        "scheduledAt": scheduled_at,
        "approval": {"status": "approved", "approvedAt": now, "approvedBy": "content-flow"},
        "engagement": {"likes": 0, "comments": 0, "shares": 0, "reach": 0},
        "createdAt": now,
        "updatedAt": now,
    }
    result = await db.social_posts.insert_one(post_doc)
    post_id = str(result.inserted_id)

    await db.content.update_one(
        {"_id": content["_id"]},
        {"$set": {"status": "scheduled", "socialPostId": result.inserted_id, "updatedAt": now}},
    )
    return post_id


async def surface_top_engagement_post(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    limit: int = 1,
) -> list[str]:
    """Return IDs of top published posts by engagement — for repurpose suggestions."""
    client_oid = parse_object_id(client_id)
    posts = (
        await db.social_posts.find(
            {"clientId": client_oid, "status": "published"},
        )
        .sort("engagement.reach", -1)
        .limit(limit)
        .to_list(limit)
    )
    ids: list[str] = []
    for post in posts:
        pid = str(post["_id"])
        reach = (post.get("engagement") or {}).get("reach", 0)
        if reach > 0:
            await db.social_posts.update_one(
                {"_id": post["_id"]},
                {
                    "$set": {
                        "repurposeSuggested": True,
                        "repurposeHint": "Top performer — repurpose into Reel/ad",
                    }
                },
            )
            ids.append(pid)
    return ids
