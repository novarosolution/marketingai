"""Meta webhook processing: WhatsApp inbound, Lead Ads, page events."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.crypto import decrypt_token
from app.services.messaging import find_contact_by_phone, handle_inbound
from app.services.phone import normalize_phone
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)
GRAPH = "https://graph.facebook.com/v21.0"


async def process_meta_webhook(db: AsyncIOMotorDatabase, payload: dict) -> dict[str, Any]:
    handled = {"whatsapp": 0, "leads": 0, "status": "ok"}

    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            field = change.get("field", "")
            value = change.get("value") or {}

            if field == "messages" or value.get("messages"):
                handled["whatsapp"] += await _process_whatsapp_messages(db, value)
            elif field == "leadgen":
                if await _process_leadgen(db, value):
                    handled["leads"] += 1
            elif field in ("feed", "mention"):
                logger.info("Meta page event field=%s (logged only)", field)

    return handled


async def _process_whatsapp_messages(db: AsyncIOMotorDatabase, value: dict) -> int:
    count = 0
    for msg in value.get("messages") or []:
        if msg.get("type") != "text":
            continue
        phone = msg.get("from", "")
        body = (msg.get("text") or {}).get("body", "")
        external_id = msg.get("id")
        contact = await find_contact_by_phone(db, client_id=None, phone=phone)
        if not contact:
            logger.info("WhatsApp inbound from unknown number %s", phone)
            continue
        await handle_inbound(
            db,
            client_id=str(contact["clientId"]),
            phone=phone,
            channel="whatsapp",
            body=body,
            external_id=external_id,
        )
        count += 1
    return count


async def _process_leadgen(db: AsyncIOMotorDatabase, value: dict) -> bool:
    leadgen_id = value.get("leadgen_id")
    page_id = value.get("page_id")
    if not leadgen_id or not page_id:
        return False

    account = await db.social_accounts.find_one(
        {"platform": "fb", "$or": [{"pageId": page_id}, {"externalId": page_id}]}
    )
    if not account:
        logger.warning("Lead webhook for unknown page_id=%s", page_id)
        return False

    token = ""
    enc = account.get("accessToken", "")
    if enc:
        try:
            token = decrypt_token(enc)
        except Exception:
            token = ""

    if not token:
        logger.warning("No page token for leadgen page_id=%s", page_id)
        return False

    lead_data = await _fetch_lead(leadgen_id, token)
    if not lead_data:
        return False

    client_id = str(account["clientId"])
    fields = {
        f.get("name", ""): (f.get("values") or [""])[0]
        for f in lead_data.get("field_data", [])
    }
    name = fields.get("full_name") or fields.get("first_name", "") or "Meta Lead"
    email = fields.get("email", "").lower()
    phone = normalize_phone(fields.get("phone_number") or fields.get("phone", ""))

    contact_id = await _upsert_lead_contact(
        db, client_id=client_id, name=name, email=email, phone=phone
    )
    await db.meta_leads.insert_one(
        {
            "clientId": parse_object_id(client_id),
            "leadgenId": leadgen_id,
            "pageId": page_id,
            "formId": value.get("form_id"),
            "contactId": parse_object_id(contact_id) if contact_id else None,
            "fields": fields,
            "createdAt": utc_now(),
        }
    )
    return True


async def _fetch_lead(leadgen_id: str, page_token: str) -> dict | None:
    url = f"{GRAPH}/{leadgen_id}"
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.get(url, params={"access_token": page_token})
    if res.status_code >= 400:
        logger.error("Lead fetch failed: %s", res.text[:300])
        return None
    return res.json()


async def _upsert_lead_contact(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    name: str,
    email: str,
    phone: str,
) -> str:
    client_oid = parse_object_id(client_id)
    query: dict[str, Any] = {"clientId": client_oid}
    if email:
        query["email"] = email
    elif phone:
        query["phone"] = phone
    else:
        query["name"] = name

    existing = await db.contacts.find_one(query)
    now = utc_now()
    if existing:
        await db.contacts.update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "lastActivityAt": now,
                    "source": existing.get("source") or "meta_lead_ad",
                },
                "$addToSet": {"tags": "meta-lead"},
            },
        )
        return str(existing["_id"])

    doc = {
        "clientId": client_oid,
        "name": name,
        "email": email,
        "phone": phone,
        "whatsapp": phone,
        "lifecycleStage": "lead",
        "source": "meta_lead_ad",
        "tags": ["meta-lead"],
        "marketingConsent": True,
        "score": 50,
        "createdAt": now,
        "lastActivityAt": now,
    }
    result = await db.contacts.insert_one(doc)
    return str(result.inserted_id)
