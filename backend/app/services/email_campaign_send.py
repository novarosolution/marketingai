"""Send email campaigns to segment audiences."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.email_html import compile_blocks_to_html, personalize_html
from app.services.email_provider import EmailDeliveryError, send_email
from app.services.email_tracking import create_send_record, inject_tracking
from app.services.segments import evaluate_segment_contacts
from app.utils.crud import get_doc_or_404, parse_object_id


async def send_campaign(
    db: AsyncIOMotorDatabase, campaign_id: str
) -> tuple[int, int, list[str]]:
    campaign = await get_doc_or_404(db.email_campaigns, campaign_id)
    if campaign.get("status") == "sent":
        return 0, 0, ["Campaign already sent"]

    segment_id = campaign.get("segmentId")
    if not segment_id:
        return 0, 0, ["No segment selected"]

    segment = await get_doc_or_404(db.segments, str(segment_id))
    client_id = str(campaign["clientId"])
    rules = segment.get("rules") or []
    contacts = await evaluate_segment_contacts(
        db, client_id=client_id, rules=rules, limit=5000
    )

    html_base = campaign.get("html") or ""
    if not html_base and campaign.get("blocks"):
        html_base = compile_blocks_to_html(campaign["blocks"])
    if not html_base:
        return 0, 0, ["Campaign has no HTML content"]

    subject = campaign.get("subject") or campaign.get("name") or "Update from Novaro"
    sent = 0
    skipped = 0
    errors: list[str] = []

    for contact in contacts:
        email = (contact.get("email") or "").strip()
        if not email:
            skipped += 1
            continue
        try:
            token = await create_send_record(
                db,
                campaign_id=campaign_id,
                contact_id=str(contact["_id"]),
                client_id=client_id,
                email=email,
            )
            body = inject_tracking(personalize_html(html_base, contact), token)
            await send_email(to=email, subject=subject, html=body)
            sent += 1
        except EmailDeliveryError as exc:
            errors.append(f"{email}: {exc}")
            skipped += 1
        except Exception as exc:
            errors.append(f"{email}: {exc}")
            skipped += 1

    await db.email_campaigns.update_one(
        {"_id": parse_object_id(campaign_id)},
        {
            "$set": {
                "status": "sent",
                "sentAt": utc_now(),
            },
            "$inc": {"stats.sent": sent},
        },
    )
    return sent, skipped, errors[:20]
