"""Web push notifications — VAPID, subscriptions, per-type prefs."""

from __future__ import annotations

import json
import logging
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

SUBSCRIPTIONS_COLL = "push_subscriptions"

PUSH_TYPE_PREFS = {
    "approval": "pushApprovals",
    "deal_at_risk": "pushDealsAtRisk",
    "deal_risk": "pushDealsAtRisk",
    "message": "pushMessages",
    "appointment": "pushAppointments",
    "reminder": "pushAppointments",
    "briefing": "pushBriefing",
    "daily_briefing": "pushBriefing",
}


def vapid_public_key() -> str:
    return settings.vapid_public_key


def push_configured() -> bool:
    return bool(settings.vapid_public_key and settings.vapid_private_key)


async def save_subscription(
    db: AsyncIOMotorDatabase,
    *,
    user_id: Any,
    team_id: Any,
    subscription: dict,
    user_agent: str = "",
) -> None:
    endpoint = subscription.get("endpoint", "")
    if not endpoint:
        return
    doc = {
        "userId": parse_object_id(user_id),
        "teamId": parse_object_id(team_id),
        "subscription": subscription,
        "userAgent": user_agent[:500],
        "updatedAt": utc_now(),
    }
    coll = getattr(db, SUBSCRIPTIONS_COLL)
    filt = {"userId": doc["userId"], "endpoint": endpoint}
    if await coll.find_one(filt):
        await coll.update_one(filt, {"$set": doc})
    else:
        await coll.insert_one({**doc, "endpoint": endpoint, "createdAt": utc_now()})


async def remove_subscription(
    db: AsyncIOMotorDatabase,
    *,
    user_id: Any,
    endpoint: str,
) -> None:
    coll = getattr(db, SUBSCRIPTIONS_COLL)
    await coll.delete_one({"userId": parse_object_id(user_id), "endpoint": endpoint})


async def list_user_subscriptions(db: AsyncIOMotorDatabase, user_id: Any) -> list[dict]:
    coll = getattr(db, SUBSCRIPTIONS_COLL)
    return await coll.find({"userId": parse_object_id(user_id)}).to_list(20)


def _push_enabled_for_user(user: dict, ntype: str) -> bool:
    prefs = user.get("notificationPrefs") or {}
    if not prefs.get("pushEnabled", True):
        return False
    key = PUSH_TYPE_PREFS.get(ntype)
    if key and prefs.get(key) is False:
        return False
    return True


async def send_push_to_user(
    db: AsyncIOMotorDatabase,
    *,
    user_id: str,
    ntype: str,
    title: str,
    body: str = "",
    url: str = "/",
    tag: str | None = None,
) -> int:
    """Send web push to all subscriptions for user. Returns count sent."""
    if not push_configured():
        return 0

    user = await db.users.find_one({"_id": parse_object_id(user_id)})
    if not user or not _push_enabled_for_user(user, ntype):
        return 0

    subs = await list_user_subscriptions(db, user_id)
    if not subs:
        return 0

    payload = json.dumps({"title": title, "body": body, "url": url, "tag": tag or ntype})
    sent = 0

    try:
        from pywebpush import webpush, WebPushException
    except ImportError:
        logger.debug("pywebpush not installed — push skipped")
        return 0

    vapid_claims = {"sub": f"mailto:{settings.vapid_contact_email}"}

    for doc in subs:
        sub = doc.get("subscription") or {}
        try:
            webpush(
                subscription_info=sub,
                data=payload,
                vapid_private_key=settings.vapid_private_key,
                vapid_claims=vapid_claims,
            )
            sent += 1
        except WebPushException as exc:
            logger.warning("Push failed (%s): %s", sub.get("endpoint", "")[:40], exc)
            if exc.response and exc.response.status_code in (404, 410):
                coll = getattr(db, SUBSCRIPTIONS_COLL)
                await coll.delete_one({"_id": doc["_id"]})
        except Exception as exc:
            logger.warning("Push error: %s", exc)

    return sent
