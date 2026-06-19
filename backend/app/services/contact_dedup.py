"""CRM contact deduplication and merge."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import get_doc_or_404, parse_object_id


def _norm_email(email: str) -> str:
    return (email or "").strip().lower()


def _norm_phone(phone: str) -> str:
    return "".join(c for c in (phone or "") if c.isdigit())[-10:]


async def find_duplicate_groups(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Return groups of contacts that share email or phone within a client."""
    client_oid = parse_object_id(client_id)
    contacts = await db.contacts.find({"clientId": client_oid}).to_list(5000)

    by_email: dict[str, list[dict]] = {}
    by_phone: dict[str, list[dict]] = {}

    for c in contacts:
        email = _norm_email(c.get("email", ""))
        phone = _norm_phone(c.get("phone", "") or c.get("whatsapp", ""))
        if email:
            by_email.setdefault(email, []).append(c)
        if phone:
            by_phone.setdefault(phone, []).append(c)

    seen: set[str] = set()
    groups: list[dict[str, Any]] = []

    def _add_group(bucket: list[dict], reason: str) -> None:
        if len(bucket) < 2:
            return
        ids = sorted(str(c["_id"]) for c in bucket)
        key = ",".join(ids)
        if key in seen:
            return
        seen.add(key)
        groups.append(
            {
                "matchReason": reason,
                "contacts": [
                    {
                        "id": str(c["_id"]),
                        "name": c.get("name", ""),
                        "email": c.get("email", ""),
                        "phone": c.get("phone", ""),
                        "score": c.get("score", 0),
                        "lifecycleStage": c.get("lifecycleStage", "lead"),
                    }
                    for c in bucket
                ],
            }
        )

    for email, bucket in by_email.items():
        if email:
            _add_group(bucket, "email")
        if len(groups) >= limit:
            break
    if len(groups) < limit:
        for phone, bucket in by_phone.items():
            if phone:
                _add_group(bucket, "phone")
            if len(groups) >= limit:
                break

    return groups[:limit]


async def merge_contacts(
    db: AsyncIOMotorDatabase,
    *,
    primary_id: str,
    secondary_ids: list[str],
    user_name: str = "System",
) -> dict[str, Any]:
    """Merge secondary contacts into primary; reassign related records."""
    primary_oid = parse_object_id(primary_id)
    primary = await get_doc_or_404(db.contacts, primary_id)
    client_oid = parse_object_id(str(primary["clientId"]))
    now = utc_now()

    merged_ids: list[str] = []
    for sid in secondary_ids:
        if sid == primary_id:
            continue
        secondary = await db.contacts.find_one(
            {"_id": parse_object_id(sid), "clientId": client_oid}
        )
        if not secondary:
            continue

        sec_oid = secondary["_id"]
        tags = list(set(primary.get("tags", []) + secondary.get("tags", [])))
        custom = {**secondary.get("customFields", {}), **primary.get("customFields", {})}
        score = max(primary.get("score", 0), secondary.get("score", 0))

        await db.contacts.update_one(
            {"_id": primary_oid},
            {
                "$set": {
                    "tags": tags,
                    "customFields": custom,
                    "score": score,
                    "lastActivityAt": now,
                    "name": primary.get("name") or secondary.get("name"),
                    "email": primary.get("email") or secondary.get("email"),
                    "phone": primary.get("phone") or secondary.get("phone"),
                    "whatsapp": primary.get("whatsapp") or secondary.get("whatsapp"),
                }
            },
        )
        primary = await db.contacts.find_one({"_id": primary_oid}) or primary

        for coll, field in (
            ("activities", "contactId"),
            ("deals", "contactId"),
            ("messages", "contactId"),
            ("appointments", "contactId"),
            ("invoices", "contactId"),
            ("workflow_enrollments", "contactId"),
        ):
            collection = getattr(db, coll)
            await collection.update_many(
                {field: sec_oid},
                {"$set": {field: primary_oid}},
            )

        await db.contacts.delete_one({"_id": sec_oid})
        merged_ids.append(sid)

    primary = await db.contacts.find_one({"_id": primary_oid}) or primary

    await db.activities.insert_one(
        {
            "contactId": primary_oid,
            "type": "status",
            "body": f"Merged {len(merged_ids)} duplicate contact(s): {', '.join(merged_ids)}",
            "by": user_name,
            "at": now,
        }
    )

    return {
        "primaryId": primary_id,
        "mergedIds": merged_ids,
        "contact": primary,
    }
