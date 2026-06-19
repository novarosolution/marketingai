"""Form submission → contact, activity, scoring, automations."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.lead_scoring import apply_score_event
from app.services.workflow_engine import emit_workflow_event
from app.utils.crud import parse_object_id


def _extract_contact_fields(
    fields: list[dict], data: dict[str, Any]
) -> dict[str, Any]:
    """Map form field values to contact columns."""
    contact: dict[str, Any] = {
        "name": "",
        "email": "",
        "phone": "",
        "whatsapp": "",
        "customFields": {},
    }
    for field in fields:
        key = field.get("name", "")
        val = data.get(key, "")
        if val is None or val == "":
            continue
        val_str = str(val).strip()
        ftype = field.get("type", "text")
        label = field.get("label", key).lower()
        if ftype == "email" or "email" in key.lower():
            contact["email"] = val_str
        elif ftype == "phone" or "phone" in key.lower() or "whatsapp" in key.lower():
            contact["phone"] = val_str
            contact["whatsapp"] = val_str
        elif ftype == "consent":
            continue
        elif "name" in key.lower() or label == "name" or label == "full name":
            contact["name"] = val_str
        else:
            contact["customFields"][key] = val
    if not contact["name"]:
        contact["name"] = contact["email"].split("@")[0] if contact["email"] else "Website Lead"
    return contact


async def trigger_form_automations(
    db: AsyncIOMotorDatabase,
    *,
    form: dict,
    contact_id: str,
    submission: dict[str, Any],
) -> None:
    settings = form.get("settings") or {}
    rules = settings.get("automationRules") or []
    tags = settings.get("tags") or []
    oid = parse_object_id(contact_id)

    if tags:
        await db.contacts.update_one(
            {"_id": oid},
            {"$addToSet": {"tags": {"$each": tags}}},
        )

    for rule in rules:
        action = rule.get("action")
        value = rule.get("value", "")
        if action == "add_tag" and value:
            await db.contacts.update_one(
                {"_id": oid},
                {"$addToSet": {"tags": value}},
            )
        elif action == "set_lifecycle_stage" and value:
            await db.contacts.update_one(
                {"_id": oid},
                {"$set": {"lifecycleStage": value}},
            )
        elif action == "log_note" and value:
            await db.activities.insert_one(
                {
                    "contactId": oid,
                    "type": "note",
                    "body": value,
                    "by": "Automation",
                    "at": utc_now(),
                }
            )


async def process_form_submit(
    db: AsyncIOMotorDatabase,
    *,
    form: dict,
    data: dict[str, Any],
    consent_given: bool,
    source: str = "form",
    session_id: str | None = None,
    utm: dict[str, str] | None = None,
) -> tuple[str, str]:
    """Create or update contact, log activity, score, run automations. Returns (contact_id, message)."""
    settings = form.get("settings") or {}
    if settings.get("dpdpConsentRequired", True) and not consent_given:
        raise ValueError("Consent is required under DPDP")

    hp_field = settings.get("honeypotField", "_hp")
    if data.get(hp_field):
        raise ValueError("Invalid submission")

    fields = form.get("fields") or []
    mapped = _extract_contact_fields(fields, data)
    client_id = form["clientId"]
    now = utc_now()
    form_name = form.get("name", "Form")
    form_id = str(form["_id"])

    existing = None
    if mapped["email"]:
        existing = await db.contacts.find_one(
            {"clientId": client_id, "email": mapped["email"]}
        )

    if existing:
        contact_oid = existing["_id"]
        updates: dict[str, Any] = {"lastActivityAt": now}
        if mapped["phone"]:
            updates["phone"] = mapped["phone"]
            updates["whatsapp"] = mapped["whatsapp"]
        if mapped["customFields"]:
            updates["customFields"] = {
                **existing.get("customFields", {}),
                **mapped["customFields"],
            }
        await db.contacts.update_one({"_id": contact_oid}, {"$set": updates})
    else:
        doc = {
            "clientId": client_id,
            "name": mapped["name"],
            "email": mapped["email"],
            "phone": mapped["phone"],
            "whatsapp": mapped["whatsapp"],
            "source": f"{source}: {form_name}",
            "tags": [],
            "lifecycleStage": "lead",
            "score": 0,
            "ownerId": None,
            "lastActivityAt": now,
            "customFields": mapped["customFields"],
            "createdAt": now,
        }
        if utm:
            doc["utm"] = utm
        result = await db.contacts.insert_one(doc)
        contact_oid = result.inserted_id

    contact_id = str(contact_oid)
    body_parts = [f"Form submission: {form_name} (id={form_id})"]
    for k, v in data.items():
        if k.startswith("_") or k == hp_field:
            continue
        body_parts.append(f"{k}: {v}")
    await db.activities.insert_one(
        {
            "contactId": contact_oid,
            "type": "note",
            "body": "\n".join(body_parts)[:2000],
            "by": "Public form",
            "at": now,
            "scoringEvent": "form_submit",
        }
    )

    await apply_score_event(
        db,
        contact_id=contact_id,
        event_type="form_submit",
        client_id=str(client_id),
    )
    await trigger_form_automations(
        db, form=form, contact_id=contact_id, submission=data
    )
    await emit_workflow_event(
        db,
        client_id=str(client_id),
        trigger_type="form_submit",
        contact_id=contact_id,
        event={"formId": str(form.get("_id", "")), "source": source},
    )

    from app.services.flow_orchestrator import emit_flow_event

    await emit_flow_event(
        db,
        event_type="form.submitted",
        client_id=str(client_id),
        contact_id=contact_id,
        payload={"source": source, "formId": form_id, "utm": utm or {}},
    )

    message = (form.get("settings") or {}).get(
        "submitMessage", "Thank you! We'll be in touch soon."
    )
    return contact_id, message
