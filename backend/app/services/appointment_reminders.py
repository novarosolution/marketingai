"""Send WhatsApp/SMS reminders before appointments."""

from __future__ import annotations

import logging
from datetime import timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.messaging import has_channel_consent, send_outbound

logger = logging.getLogger(__name__)


async def run_appointment_reminders(db: AsyncIOMotorDatabase) -> dict[str, int]:
    now = utc_now()
    sent = 0
    skipped = 0

    availability_docs = await db.availability.find({"enabled": True}).to_list(200)
    by_client = {str(a["clientId"]): a for a in availability_docs}

    for client_id, avail in by_client.items():
        hours = int(avail.get("reminderHoursBefore", 24))
        window_start = now
        window_end = now + timedelta(hours=hours + 1)

        cursor = db.appointments.find(
            {
                "clientId": avail["clientId"],
                "reminderSent": False,
                "status": {"$in": ["scheduled", "confirmed"]},
                "start": {"$gte": window_start, "$lte": window_end},
            }
        )

        async for appt in cursor:
            contact_id = str(appt.get("contactId", ""))
            if not contact_id:
                skipped += 1
                continue

            contact = await db.contacts.find_one({"_id": appt["contactId"]})
            if not contact:
                skipped += 1
                continue

            start = appt["start"]
            start_str = start.strftime("%d %b %Y at %I:%M %p") if hasattr(start, "strftime") else str(start)
            body = (
                f"Reminder: Your {appt.get('service', 'appointment')} is scheduled for {start_str}. "
                f"Reply if you need to reschedule."
            )

            channels = avail.get("reminderChannels") or ["whatsapp"]
            delivered = False
            for ch in channels:
                if ch not in ("whatsapp", "sms"):
                    continue
                if not has_channel_consent(contact, ch):
                    continue
                try:
                    await send_outbound(
                        db,
                        client_id=client_id,
                        contact_id=contact_id,
                        channel=ch,
                        body=body,
                    )
                    delivered = True
                except Exception:
                    logger.exception("Reminder failed %s for %s", ch, appt.get("_id"))

            if delivered:
                await db.appointments.update_one(
                    {"_id": appt["_id"]},
                    {"$set": {"reminderSent": True}},
                )
                sent += 1
            else:
                skipped += 1

    return {"sent": sent, "skipped": skipped}
