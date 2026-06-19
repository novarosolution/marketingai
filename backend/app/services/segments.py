"""Evaluate audience segments against contacts."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id


def _rule_matches(contact: dict, rule: dict) -> bool:
    field = rule.get("field", "")
    op = rule.get("op", "eq")
    value = rule.get("value", "")

    if field == "tags":
        tags = contact.get("tags") or []
        if op == "contains":
            return value in tags
        if op == "eq":
            return value in tags
        return False

    actual = contact.get(field)
    if actual is None and field == "lifecycleStage":
        actual = contact.get("lifecycleStage")

    if op == "eq":
        return str(actual) == str(value)
    if op == "neq":
        return str(actual) != str(value)
    if op == "contains":
        return value.lower() in str(actual).lower()
    if op == "gte":
        try:
            return float(actual) >= float(value)
        except (TypeError, ValueError):
            return False
    if op == "lte":
        try:
            return float(actual) <= float(value)
        except (TypeError, ValueError):
            return False
    if op == "in":
        options = [v.strip() for v in value.split(",") if v.strip()]
        return str(actual) in options
    return False


def contact_matches_rules(contact: dict, rules: list[dict]) -> bool:
    if not rules:
        return True
    return all(_rule_matches(contact, r) for r in rules)


async def get_suppressed_emails(
    db: AsyncIOMotorDatabase, client_id: str
) -> set[str]:
    emails: set[str] = set()
    client_oid = parse_object_id(client_id)
    async for doc in db.email_suppressions.find({"clientId": client_oid}):
        if doc.get("email"):
            emails.add(doc["email"].lower())
    return emails


async def evaluate_segment_contacts(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    rules: list[dict],
    limit: int | None = None,
) -> list[dict]:
    """Return contacts matching segment rules, excluding unsubscribed / no consent."""
    client_oid = parse_object_id(client_id)
    suppressed = await get_suppressed_emails(db, client_id)
    query: dict[str, Any] = {"clientId": client_oid, "email": {"$nin": ["", None]}}
    cursor = db.contacts.find(query)
    if limit:
        cursor = cursor.limit(limit * 5)
    results: list[dict] = []
    async for contact in cursor:
        email = (contact.get("email") or "").strip().lower()
        if not email or email in suppressed:
            continue
        if contact.get("emailOptOut") is True:
            continue
        if contact.get("marketingConsent") is False:
            continue
        if not contact_matches_rules(contact, rules):
            continue
        results.append(contact)
        if limit and len(results) >= limit:
            break
    return results


async def count_segment(
    db: AsyncIOMotorDatabase, *, client_id: str, rules: list[dict]
) -> int:
    contacts = await evaluate_segment_contacts(
        db, client_id=client_id, rules=rules, limit=None
    )
    return len(contacts)


async def evaluate_messaging_contacts(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    channel: str,
    rules: list[dict],
    limit: int | None = None,
) -> list[dict]:
    """Contacts matching segment rules with phone + channel consent (DPDP)."""
    client_oid = parse_object_id(client_id)
    query: dict[str, Any] = {"clientId": client_oid}
    cursor = db.contacts.find(query)
    if limit:
        cursor = cursor.limit(limit * 5)
    results: list[dict] = []
    async for contact in cursor:
        if contact.get("emailOptOut") is True:
            continue
        if contact.get("marketingConsent") is False:
            continue
        if channel == "whatsapp" and contact.get("whatsappConsent") is False:
            continue
        if channel == "sms" and contact.get("smsConsent") is False:
            continue
        phone = contact.get("whatsapp") if channel == "whatsapp" else contact.get("phone")
        if not phone and channel == "whatsapp":
            phone = contact.get("phone")
        if not phone and channel == "sms":
            phone = contact.get("whatsapp")
        if not phone:
            continue
        if not contact_matches_rules(contact, rules):
            continue
        results.append(contact)
        if limit and len(results) >= limit:
            break
    return results
