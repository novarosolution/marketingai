"""Google Business Profile API (mock + My Business API stub)."""

from __future__ import annotations

import logging
import random
import uuid
from datetime import timedelta

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

GBP_API = "https://mybusiness.googleapis.com/v4"


async def get_or_create_profile(db: AsyncIOMotorDatabase, client_id: str) -> dict:
    client_oid = parse_object_id(client_id)
    doc = await db.gbp_profiles.find_one({"clientId": client_oid})
    if doc:
        return doc

    now = utc_now()
    doc = {
        "clientId": client_oid,
        "gbpAccountId": f"accounts/demo-{client_id[:8]}",
        "locationName": "Demo Business Location",
        "posts": [],
        "reviews": [],
        "insights": {"views": 0, "searches": 0, "actions": 0, "period": "28d"},
        "updatedAt": now,
    }
    result = await db.gbp_profiles.insert_one(doc)
    doc["_id"] = result.inserted_id
    return doc


async def sync_gbp_from_google(db: AsyncIOMotorDatabase, client_id: str) -> dict:
    """Pull reviews/insights from Google or generate mock data."""
    profile = await get_or_create_profile(db, client_id)
    if settings.google_client_id and settings.google_client_secret:
        token = profile.get("accessToken")
        if token:
            try:
                return await _sync_live(db, profile, token)
            except Exception as exc:
                logger.warning("GBP live sync failed: %s", exc)

    return await _sync_mock(db, profile)


async def _sync_mock(db: AsyncIOMotorDatabase, profile: dict) -> dict:
    now = utc_now()
    reviews = [
        {
            "id": f"rev-{i}",
            "author": name,
            "rating": random.randint(4, 5),
            "comment": comment,
            "reply": "",
            "createTime": now - timedelta(days=random.randint(1, 60)),
        }
        for i, (name, comment) in enumerate(
            [
                ("Amit P.", "Great service for our clinic's Google ads!"),
                ("Neha S.", "Team responds quickly on WhatsApp."),
                ("Rajesh K.", "Helped us rank for local keywords in Ahmedabad."),
            ]
        )
    ]
    insights = {
        "views": random.randint(800, 3500),
        "searches": random.randint(400, 2000),
        "actions": random.randint(50, 300),
        "period": "28d",
    }
    await db.gbp_profiles.update_one(
        {"_id": profile["_id"]},
        {"$set": {"reviews": reviews, "insights": insights, "updatedAt": now}},
    )
    profile["reviews"] = reviews
    profile["insights"] = insights
    return profile


async def _sync_live(db: AsyncIOMotorDatabase, profile: dict, token: str) -> dict:
    account_id = profile.get("gbpAccountId", "")
    async with httpx.AsyncClient(timeout=30) as client:
        loc_res = await client.get(
            f"{GBP_API}/{account_id}/locations",
            headers={"Authorization": f"Bearer {token}"},
        )
        if loc_res.status_code >= 400:
            raise ValueError(loc_res.text[:300])
        locations = loc_res.json().get("locations") or []
        if locations:
            profile["locationName"] = locations[0].get("locationName", "")

        reviews: list[dict] = []
        for loc in locations[:1]:
            loc_name = loc.get("name", "")
            rev_res = await client.get(
                f"{GBP_API}/{loc_name}/reviews",
                headers={"Authorization": f"Bearer {token}"},
            )
            if rev_res.status_code < 400:
                for r in rev_res.json().get("reviews") or []:
                    reviews.append(
                        {
                            "id": r.get("reviewId", ""),
                            "author": r.get("reviewer", {}).get("displayName", ""),
                            "rating": r.get("starRating", 5),
                            "comment": r.get("comment", ""),
                            "reply": (r.get("reviewReply") or {}).get("comment", ""),
                            "createTime": utc_now(),
                        }
                    )
    insights = profile.get("insights") or {}
    await db.gbp_profiles.update_one(
        {"_id": profile["_id"]},
        {
            "$set": {
                "reviews": reviews,
                "locationName": profile.get("locationName", ""),
                "insights": insights,
                "updatedAt": utc_now(),
            }
        },
    )
    profile["reviews"] = reviews
    return profile


async def create_gbp_post(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    summary: str,
    call_to_action: str = "LEARN_MORE",
) -> dict:
    profile = await get_or_create_profile(db, client_id)
    post = {
        "id": str(uuid.uuid4())[:12],
        "summary": summary,
        "callToAction": call_to_action,
        "state": "LIVE",
        "createdAt": utc_now(),
    }

    if settings.google_client_id and profile.get("accessToken"):
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                res = await client.post(
                    f"{GBP_API}/{profile['gbpAccountId']}/localPosts",
                    headers={"Authorization": f"Bearer {profile['accessToken']}"},
                    json={
                        "languageCode": "en",
                        "summary": summary,
                        "callToAction": {"actionType": call_to_action},
                        "topicType": "STANDARD",
                    },
                )
            if res.status_code < 400:
                post["id"] = res.json().get("name", post["id"])
        except Exception as exc:
            logger.info("GBP post mock fallback: %s", exc)

    await db.gbp_profiles.update_one(
        {"_id": profile["_id"]},
        {
            "$push": {"posts": post},
            "$set": {"updatedAt": utc_now()},
        },
    )
    return post
