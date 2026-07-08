"""DPDP Act — contact data export and erasure."""

from __future__ import annotations

import json
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import get_doc_or_404, parse_object_id


async def export_contact_data(
    db: AsyncIOMotorDatabase,
    contact_id: str,
) -> dict[str, Any]:
    """Export all personal data held for a contact (DPDP data portability)."""
    await get_doc_or_404(db.contacts, contact_id)
    cid = parse_object_id(contact_id)
    contact = await db.contacts.find_one({"_id": cid})
    if not contact:
        raise ValueError("Contact not found")

    activities = await db.activities.find({"contactId": cid}).sort("at", -1).to_list(500)
    messages = await db.messages.find({"contactId": cid}).sort("createdAt", -1).to_list(500)
    deals = await db.deals.find({"contactId": cid}).to_list(100)
    appointments = await db.appointments.find({"contactId": cid}).to_list(100)
    invoices = await db.invoices.find({"contactId": cid}).to_list(100)

    def _serialize(doc: dict) -> dict:
        out = {}
        for k, v in doc.items():
            if isinstance(v, ObjectId):
                out[k] = str(v)
            elif hasattr(v, "isoformat"):
                out[k] = v.isoformat()
            else:
                out[k] = v
        return out

    return {
        "exportedAt": utc_now().isoformat(),
        "contact": _serialize(contact),
        "activities": [_serialize(a) for a in activities],
        "messages": [_serialize(m) for m in messages],
        "deals": [_serialize(d) for d in deals],
        "appointments": [_serialize(a) for a in appointments],
        "invoices": [_serialize(i) for i in invoices],
    }


def export_contact_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, default=str)


async def erase_contact_data(
    db: AsyncIOMotorDatabase,
    contact_id: str,
    *,
    reason: str = "DPDP erasure request",
) -> dict[str, str]:
    """Right to erasure — delete contact and linked PII (keeps anonymized audit)."""
    contact = await db.contacts.find_one({"_id": parse_object_id(contact_id)})
    if not contact:
        await get_doc_or_404(db.contacts, contact_id)
    cid = parse_object_id(contact_id)
    client_id = str(contact["clientId"])

    await db.activities.delete_many({"contactId": cid})
    await db.messages.delete_many({"contactId": cid})
    await db.workflow_enrollments.delete_many({"contactId": cid})

    anon = {"contactId": None, "contactName": "[erased]", "contactEmail": "[erased]"}
    await db.deals.update_many({"contactId": cid}, {"$set": anon, "$unset": {"contactPhone": ""}})
    await db.invoices.update_many({"contactId": cid}, {"$set": anon})

    await db.contacts.delete_one({"_id": cid})

    await db.audit_logs.insert_one(
        {
            "clientId": parse_object_id(client_id),
            "action": "dpdp_erase",
            "resource": "contacts",
            "resourceId": contact_id,
            "at": utc_now(),
            "meta": {"reason": reason, "anonymized": True},
        }
    )

    return {"status": "erased", "contactId": contact_id}
