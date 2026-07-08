"""Notifications, @mentions, and email delivery."""

from __future__ import annotations

import logging
import re
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.email_provider import send_email
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

MENTION_PATTERN = re.compile(r"@([\w.+-]+@[\w.-]+\.\w+|[\w.-]+)")

IN_APP_TYPE_PREFS: dict[str, str] = {
    "approval": "inAppApprovals",
    "deal_at_risk": "inAppDealsAtRisk",
    "deal_risk": "inAppDealsAtRisk",
    "message": "inAppMessages",
    "reminder": "inAppReminders",
    "task_due": "inAppReminders",
    "appointment": "inAppReminders",
    "system": "inAppSystem",
    "daily_briefing": "inAppSystem",
    "activity": "inAppSystem",
    "mention": "inAppMentions",
    "comment": "inAppMentions",
    "task_assigned": "inAppTasks",
}

EMAIL_TYPE_PREFS: dict[str, str] = {
    "approval": "emailApprovals",
    "mention": "emailMentions",
    "comment": "emailMentions",
    "task_assigned": "emailTasks",
    "task_due": "emailTasks",
    "daily_briefing": "emailBriefing",
}


def _in_app_enabled(user: dict, ntype: str) -> bool:
    prefs = user.get("notificationPrefs") or {}
    if prefs.get("inAppAll") is False:
        return False
    key = IN_APP_TYPE_PREFS.get(ntype)
    if key and prefs.get(key) is False:
        return False
    return True


def _email_enabled(user: dict, ntype: str) -> bool:
    prefs = user.get("notificationPrefs") or {}
    key = EMAIL_TYPE_PREFS.get(ntype)
    if key and prefs.get(key) is False:
        return False
    return True


async def resolve_mentions(
    db: AsyncIOMotorDatabase,
    *,
    text: str,
    team_id: Any,
) -> list[dict]:
    """Find team users referenced via @email or @FirstName in text."""
    tokens = MENTION_PATTERN.findall(text)
    if not tokens:
        return []

    users = await db.users.find({"teamId": team_id}).to_list(100)
    matched: list[dict] = []
    seen: set[str] = set()
    for token in tokens:
        token_lower = token.lower()
        for user in users:
            uid = str(user["_id"])
            if uid in seen:
                continue
            email = (user.get("email") or "").lower()
            name = (user.get("name") or "").lower()
            first = name.split()[0] if name else ""
            if token_lower == email or token_lower == name.replace(" ", "") or token_lower == first:
                matched.append(user)
                seen.add(uid)
                break
    return matched


async def notify_user(
    db: AsyncIOMotorDatabase,
    *,
    user_id: str,
    ntype: str,
    title: str,
    body: str = "",
    link: str = "",
    client_id: str = "",
    send_email_alert: bool = True,
) -> None:
    user = await db.users.find_one({"_id": parse_object_id(user_id)})
    if not user:
        return

    in_app = _in_app_enabled(user, ntype)
    email_ok = send_email_alert and _email_enabled(user, ntype) and user.get("email")

    if not in_app and not email_ok:
        return

    doc = {
        "userId": parse_object_id(user_id),
        "clientId": client_id,
        "type": ntype,
        "title": title,
        "body": body,
        "link": link,
        "read": False,
        "emailSent": False,
        "createdAt": utc_now(),
    }
    result = None
    if in_app:
        result = await db.notifications.insert_one(doc)

    if email_ok and user.get("email"):
        try:
            html = f"<p>{body or title}</p>"
            if link:
                html += f'<p><a href="{link}">Open in Novaro</a></p>'
            await send_email(
                to=user["email"],
                subject=f"Novaro: {title}",
                html=html,
            )
            if result:
                await db.notifications.update_one(
                    {"_id": result.inserted_id},
                    {"$set": {"emailSent": True}},
                )
        except Exception:
            logger.exception("Notification email failed for user %s", user_id)

    if not in_app:
        return

    try:
        from app.services.push_service import send_push_to_user, PUSH_TYPE_PREFS

        push_type = ntype if ntype in PUSH_TYPE_PREFS else "approval"
        await send_push_to_user(
            db,
            user_id=user_id,
            ntype=push_type,
            title=title,
            body=body or title,
            url=link or "/",
            tag=ntype,
        )
    except Exception:
        logger.debug("Push notification skipped for user %s", user_id)


async def notify_mentions(
    db: AsyncIOMotorDatabase,
    *,
    text: str,
    team_id: Any,
    author_name: str,
    client_id: str,
    link: str,
    context: str = "comment",
) -> list[str]:
    mentioned = await resolve_mentions(db, text=text, team_id=team_id)
    ids: list[str] = []
    for user in mentioned:
        uid = str(user["_id"])
        ids.append(uid)
        await notify_user(
            db,
            user_id=uid,
            ntype="mention",
            title=f"{author_name} mentioned you",
            body=text[:280],
            link=link,
            client_id=client_id,
        )
    return ids
