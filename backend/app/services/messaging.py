"""Core messaging: send, receive, auto-reply, broadcast."""

from __future__ import annotations

import re
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.contact_activity import log_message_activity
from app.services.phone import normalize_phone
from app.services.segments import evaluate_messaging_contacts
from app.utils.crud import get_doc_or_404
from app.services.sms_provider import SMSError, send_sms
from app.services.whatsapp_cloud import WhatsAppError, send_whatsapp_template, send_whatsapp_text
from app.utils.crud import parse_object_id


def _phone_for_contact(contact: dict, channel: str) -> str:
    if channel == "whatsapp":
        return contact.get("whatsapp") or contact.get("phone") or ""
    return contact.get("phone") or contact.get("whatsapp") or ""


def has_channel_consent(contact: dict, channel: str) -> bool:
    if contact.get("emailOptOut") is True:
        return False
    if channel == "whatsapp":
        if contact.get("whatsappConsent") is False:
            return False
        return contact.get("marketingConsent") is not False
    if channel == "sms":
        if contact.get("smsConsent") is False:
            return False
        return contact.get("marketingConsent") is not False
    return True


async def get_messaging_settings(db: AsyncIOMotorDatabase, client_id: str) -> dict:
    doc = await db.messaging_settings.find_one(
        {"clientId": parse_object_id(client_id)}
    )
    return doc or {
        "autoReplies": [],
        "defaultWhatsappReply": "Thanks for your message! Our team will respond shortly.",
    }


async def store_message(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str,
    channel: str,
    direction: str,
    body: str,
    status: str,
    template_id: str | None = None,
    external_id: str | None = None,
) -> dict:
    doc = {
        "clientId": parse_object_id(client_id),
        "contactId": parse_object_id(contact_id),
        "channel": channel,
        "direction": direction,
        "body": body,
        "templateId": template_id,
        "status": status,
        "externalId": external_id,
        "createdAt": utc_now(),
    }
    result = await db.messages.insert_one(doc)
    doc["_id"] = result.inserted_id
    await db.contacts.update_one(
        {"_id": parse_object_id(contact_id)},
        {"$set": {"lastActivityAt": utc_now()}},
    )
    if channel in ("whatsapp", "email", "sms") and status != "failed":
        await log_message_activity(
            db,
            contact_id=contact_id,
            channel=channel,
            direction=direction,
            body=body,
        )
    return doc


async def send_outbound(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str,
    channel: str,
    body: str,
    template_id: str | None = None,
) -> dict:
    contact = await get_doc_or_404(db.contacts, contact_id)
    if str(contact.get("clientId")) != str(parse_object_id(client_id)):
        raise ValueError("Contact does not belong to client")
    if not has_channel_consent(contact, channel):
        raise ValueError("Contact has not consented to this channel (DPDP)")

    phone = _phone_for_contact(contact, channel)
    if not phone:
        raise ValueError("Contact has no phone number")

    external_id = None
    status = "sent"

    try:
        if channel == "whatsapp":
            if template_id:
                tpl = await get_doc_or_404(db.whatsapp_templates, template_id)
                result = await send_whatsapp_template(
                    to=phone,
                    template_name=tpl.get("waTemplateName", tpl.get("name", "")),
                    language=tpl.get("language", "en"),
                )
            else:
                result = await send_whatsapp_text(to=phone, body=body)
            msgs = result.get("messages") or []
            external_id = msgs[0].get("id") if msgs else None
        elif channel == "sms":
            result = await send_sms(to=phone, body=body)
            external_id = result.get("sid")
        else:
            raise ValueError(f"Unknown channel: {channel}")
    except (WhatsAppError, SMSError) as exc:
        status = "failed"
        doc = await store_message(
            db,
            client_id=client_id,
            contact_id=contact_id,
            channel=channel,
            direction="outbound",
            body=body,
            status=status,
            template_id=template_id,
        )
        raise ValueError(str(exc)) from exc

    return await store_message(
        db,
        client_id=client_id,
        contact_id=contact_id,
        channel=channel,
        direction="outbound",
        body=body,
        status=status,
        template_id=template_id,
        external_id=external_id,
    )


async def find_contact_by_phone(
    db: AsyncIOMotorDatabase, *, client_id: str | None, phone: str
) -> dict | None:
    norm = normalize_phone(phone)
    if not norm:
        return None
    query: dict[str, Any] = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id)
    async for c in db.contacts.find(query):
        for field in ("phone", "whatsapp"):
            if normalize_phone(c.get(field, "")) == norm:
                return c
    return None


async def handle_inbound(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    phone: str,
    channel: str,
    body: str,
    external_id: str | None = None,
) -> dict | None:
    contact = await find_contact_by_phone(db, client_id=client_id, phone=phone)
    if not contact:
        return None

    cid = str(contact["_id"])
    await store_message(
        db,
        client_id=client_id,
        contact_id=cid,
        channel=channel,
        direction="inbound",
        body=body,
        status="received",
        external_id=external_id,
    )

    settings = await get_messaging_settings(db, client_id)
    reply_text = None
    body_lower = body.lower().strip()
    for rule in settings.get("autoReplies") or []:
        if not rule.get("enabled", True):
            continue
        kw = (rule.get("keyword") or "").lower()
        if kw and kw in body_lower:
            reply_text = rule.get("reply", "")
            break

    if not reply_text and channel == "whatsapp":
        reply_text = settings.get("defaultWhatsappReply")

    if reply_text and has_channel_consent(contact, channel):
        try:
            await send_outbound(
                db,
                client_id=client_id,
                contact_id=cid,
                channel=channel,
                body=reply_text,
            )
        except ValueError:
            pass

    return contact


async def broadcast_to_segment(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    segment_id: str,
    channel: str,
    body: str,
    template_id: str | None = None,
) -> tuple[int, int, list[str]]:
    segment = await get_doc_or_404(db.segments, segment_id)
    rules = segment.get("rules") or []
    contacts = await evaluate_messaging_contacts(
        db, client_id=client_id, channel=channel, rules=rules, limit=5000
    )
    sent = 0
    skipped = 0
    errors: list[str] = []

    for contact in contacts:
        if not has_channel_consent(contact, channel):
            skipped += 1
            continue
        phone = _phone_for_contact(contact, channel)
        if not phone:
            skipped += 1
            continue
        try:
            personalized = body.replace("{{name}}", contact.get("name", "there"))
            personalized = re.sub(
                r"\{\{first_name\}\}",
                (contact.get("name") or "there").split()[0],
                personalized,
            )
            await send_outbound(
                db,
                client_id=client_id,
                contact_id=str(contact["_id"]),
                channel=channel,
                body=personalized,
                template_id=template_id,
            )
            sent += 1
        except ValueError as exc:
            errors.append(f"{contact.get('name', '?')}: {exc}")
            skipped += 1

    return sent, skipped, errors[:20]
