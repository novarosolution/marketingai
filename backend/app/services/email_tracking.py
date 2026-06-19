"""Open pixel, click redirect, unsubscribe tracking."""

from __future__ import annotations

import re
import secrets
from typing import Any
from urllib.parse import quote, unquote

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.utils.crud import parse_object_id

PIXEL_GIF = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x01"
    b"\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


def new_tracking_token() -> str:
    return secrets.token_urlsafe(24)


def _api_base() -> str:
    return settings.api_base_url.rstrip("/")


def tracking_pixel_url(token: str) -> str:
    return f"{_api_base()}/api/public/email/open/{token}.gif"


def click_redirect_url(token: str, target: str) -> str:
    return f"{_api_base()}/api/public/email/click/{token}?url={quote(target, safe='')}"


def unsubscribe_url(token: str) -> str:
    return f"{_api_base()}/api/public/email/unsubscribe/{token}"


def inject_tracking(html: str, token: str) -> str:
    """Wrap links and append open pixel."""
    unsub = unsubscribe_url(token)
    html = html.replace("{{unsubscribe_url}}", unsub)

    def replace_link(match: re.Match[str]) -> str:
        href = match.group(1)
        if href.startswith("mailto:") or "/email/unsubscribe/" in href:
            return match.group(0)
        wrapped = click_redirect_url(token, href)
        return f'href="{wrapped}"'

    html = re.sub(r'href="([^"]+)"', replace_link, html)
    pixel = f'<img src="{tracking_pixel_url(token)}" width="1" height="1" alt="" style="display:none" />'
    if "</body>" in html.lower():
        html = re.sub(r"</body>", pixel + "</body>", html, count=1, flags=re.I)
    else:
        html += pixel
    return html


async def create_send_record(
    db: AsyncIOMotorDatabase,
    *,
    campaign_id: str,
    contact_id: str,
    client_id: str,
    email: str,
) -> str:
    token = new_tracking_token()
    await db.email_sends.insert_one(
        {
            "campaignId": parse_object_id(campaign_id),
            "contactId": parse_object_id(contact_id),
            "clientId": parse_object_id(client_id),
            "email": email.lower(),
            "token": token,
            "opened": False,
            "clicked": False,
            "createdAt": utc_now(),
        }
    )
    return token


async def record_open(db: AsyncIOMotorDatabase, token: str) -> None:
    doc = await db.email_sends.find_one({"token": token})
    if not doc or doc.get("opened"):
        return
    await db.email_sends.update_one(
        {"token": token}, {"$set": {"opened": True, "openedAt": utc_now()}}
    )
    await db.email_campaigns.update_one(
        {"_id": doc["campaignId"]}, {"$inc": {"stats.opens": 1}}
    )
    from app.services.lead_scoring import apply_score_event

    await apply_score_event(
        db,
        contact_id=str(doc["contactId"]),
        event_type="email_open",
        client_id=str(doc["clientId"]),
    )


async def record_click(db: AsyncIOMotorDatabase, token: str, url: str) -> str:
    doc = await db.email_sends.find_one({"token": token})
    target = unquote(url)
    if doc and not doc.get("clicked"):
        await db.email_sends.update_one(
            {"token": token},
            {"$set": {"clicked": True, "clickedAt": utc_now(), "clickedUrl": target}},
        )
        await db.email_campaigns.update_one(
            {"_id": doc["campaignId"]}, {"$inc": {"stats.clicks": 1}}
        )
    return target


async def record_unsubscribe(db: AsyncIOMotorDatabase, token: str) -> dict[str, Any] | None:
    doc = await db.email_sends.find_one({"token": token})
    if not doc:
        return None
    now = utc_now()
    await db.email_suppressions.update_one(
        {"clientId": doc["clientId"], "email": doc["email"]},
        {
            "$set": {
                "contactId": doc["contactId"],
                "unsubscribedAt": now,
                "source": "campaign_unsubscribe",
            }
        },
        upsert=True,
    )
    await db.contacts.update_one(
        {"_id": doc["contactId"]},
        {"$set": {"emailOptOut": True, "marketingConsent": False}},
    )
    await db.email_campaigns.update_one(
        {"_id": doc["campaignId"]}, {"$inc": {"stats.unsub": 1}}
    )
    return doc
