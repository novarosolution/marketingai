"""Auto-log CRM activities from messaging events."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import parse_object_id


async def log_message_activity(
    db: AsyncIOMotorDatabase,
    *,
    contact_id: str,
    channel: str,
    direction: str,
    body: str,
) -> None:
    """Create timeline entry when email/SMS/WhatsApp is sent or received."""
    activity_type = "whatsapp" if channel == "whatsapp" else "email" if channel == "email" else "note"
    prefix = "Received" if direction == "inbound" else "Sent"
    label = {"whatsapp": "WhatsApp", "email": "Email", "sms": "SMS"}.get(
        channel, channel.upper()
    )
    snippet = (body or "")[:240]
    await db.activities.insert_one(
        {
            "contactId": parse_object_id(contact_id),
            "type": activity_type,
            "body": f"{prefix} {label}: {snippet}",
            "by": f"{label} automation",
            "at": utc_now(),
            "meta": {"channel": channel, "direction": direction},
        }
    )
