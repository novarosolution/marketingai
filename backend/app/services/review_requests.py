"""Send review-request links after purchase or visit."""

from __future__ import annotations

import logging

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.email_provider import send_email
from app.services.messaging import has_channel_consent, send_outbound
from app.utils.crud import get_doc_or_404, parse_object_id

logger = logging.getLogger(__name__)


def _default_links(client_id: str, google_link: str, fb_link: str) -> tuple[str, str]:
    g = google_link or f"https://g.page/r/novaro-{client_id[:8]}/review"
    f = fb_link or f"{settings.frontend_origin.rstrip('/')}/review/fb-{client_id[:8]}"
    return g, f


def _build_message(
    *,
    contact_name: str,
    business_name: str,
    trigger: str,
    google_link: str,
    fb_link: str,
) -> str:
    occasion = "your recent visit" if trigger == "visit" else "your recent purchase"
    return (
        f"Hi {contact_name or 'there'}, thank you for {occasion} at {business_name}! "
        f"If you have a moment, we'd love your feedback:\n"
        f"Google: {google_link}\n"
        f"Facebook: {fb_link}\n"
        f"— Team {business_name}"
    )


async def send_review_request(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str,
    channels: list[str],
    trigger: str = "purchase",
    google_link: str = "",
    fb_link: str = "",
) -> dict[str, str | bool]:
    contact = await get_doc_or_404(db.contacts, contact_id)
    client = await get_doc_or_404(db.clients, client_id)
    g_link, f_link = _default_links(client_id, google_link, fb_link)
    body = _build_message(
        contact_name=contact.get("name", ""),
        business_name=client.get("name", "us"),
        trigger=trigger,
        google_link=g_link,
        fb_link=f_link,
    )

    results: dict[str, str | bool] = {}
    for channel in channels:
        try:
            if channel == "email":
                email = contact.get("email", "")
                if not email:
                    results["email"] = "no_email"
                    continue
                await send_email(
                    to=email,
                    subject=f"How was your experience with {client.get('name', 'us')}?",
                    html=f"<p>{body.replace(chr(10), '<br/>')}</p>",
                )
                results["email"] = True
            elif channel in ("whatsapp", "sms"):
                if not has_channel_consent(contact, channel):
                    results[channel] = "no_consent"
                    continue
                await send_outbound(
                    db,
                    client_id=client_id,
                    contact_id=contact_id,
                    channel=channel,
                    body=body[:1600],
                )
                results[channel] = True
        except Exception as exc:
            logger.exception("Review request failed on %s", channel)
            results[channel] = str(exc)[:120]

    await db.review_requests.insert_one(
        {
            "clientId": parse_object_id(client_id),
            "contactId": parse_object_id(contact_id),
            "channels": channels,
            "trigger": trigger,
            "googleLink": g_link,
            "fbLink": f_link,
            "results": results,
            "sentAt": utc_now(),
        }
    )
    return results
