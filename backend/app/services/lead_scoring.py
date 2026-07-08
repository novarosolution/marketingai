"""Config-driven lead scoring engine."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.models.lead_scoring import ScoringRule
from app.utils.crud import parse_object_id

DEFAULT_RULES: list[dict[str, Any]] = [
    {"eventType": "email_open", "points": 5, "enabled": True, "label": "Email opened"},
    {"eventType": "form_submit", "points": 15, "enabled": True, "label": "Form submitted"},
    {"eventType": "reply", "points": 10, "enabled": True, "label": "Reply received"},
    {"eventType": "call", "points": 8, "enabled": True, "label": "Call logged"},
    {"eventType": "meeting", "points": 12, "enabled": True, "label": "Meeting held"},
    {"eventType": "whatsapp_sent", "points": 3, "enabled": True, "label": "WhatsApp sent"},
]

ACTIVITY_SCORING_MAP: dict[str, str] = {
    "call": "call",
    "meeting": "meeting",
    "whatsapp": "whatsapp_sent",
    "email": "email_open",
}


async def get_rules(
    db: AsyncIOMotorDatabase, client_id: str | None = None
) -> list[ScoringRule]:
    query: dict[str, Any] = {}
    if client_id:
        oid = parse_object_id(client_id, "clientId")
        doc = await db.lead_scoring_config.find_one({"clientId": oid})
        if doc:
            return [ScoringRule.model_validate(r) for r in doc.get("rules", [])]
    global_doc = await db.lead_scoring_config.find_one({"clientId": None})
    if global_doc:
        return [ScoringRule.model_validate(r) for r in global_doc.get("rules", [])]
    return [ScoringRule.model_validate(r) for r in DEFAULT_RULES]


async def apply_score_event(
    db: AsyncIOMotorDatabase,
    *,
    contact_id: str,
    event_type: str,
    client_id: str | None = None,
) -> int:
    """Apply scoring rule; returns new score."""
    rules = await get_rules(db, client_id)
    points = 0
    for rule in rules:
        if rule.enabled and rule.event_type == event_type:
            points = rule.points
            break
    if points == 0:
        contact = await db.contacts.find_one({"_id": parse_object_id(contact_id)})
        return contact.get("score", 0) if contact else 0

    contact_before = await db.contacts.find_one({"_id": parse_object_id(contact_id)})
    prev_score = contact_before.get("score", 0) if contact_before else 0

    result = await db.contacts.find_one_and_update(
        {"_id": parse_object_id(contact_id)},
        {
            "$inc": {"score": points},
            "$set": {"lastActivityAt": utc_now()},
        },
        return_document=True,
    )
    new_score = result.get("score", 0) if result else prev_score

    if new_score > prev_score and client_id:
        from app.services.flow_orchestrator import emit_flow_event

        await emit_flow_event(
            db,
            event_type="score.updated",
            client_id=client_id,
            contact_id=contact_id,
            payload={"newScore": new_score, "prevScore": prev_score},
        )

    return new_score


async def ensure_default_config(db: AsyncIOMotorDatabase) -> None:
    existing = await db.lead_scoring_config.find_one({"clientId": None})
    if not existing:
        await db.lead_scoring_config.insert_one(
            {
                "clientId": None,
                "rules": DEFAULT_RULES,
                "thresholds": [
                    {"minScore": 30, "lifecycleStage": "mql", "createDeal": False},
                    {"minScore": 50, "lifecycleStage": "sql", "createDeal": True, "dealValue": 25000},
                ],
            }
        )
