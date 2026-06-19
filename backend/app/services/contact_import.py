"""CSV import with configurable column mapping."""

from __future__ import annotations

import csv
import io
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import parse_object_id

DEFAULT_MAPPING = {
    "name": "name",
    "email": "email",
    "phone": "phone",
    "whatsapp": "whatsapp",
    "source": "source",
    "tags": "tags",
    "lifecycleStage": "lifecycleStage",
}

VALID_STAGES = {"lead", "mql", "sql", "customer", "lost"}


async def import_contacts_with_mapping(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    csv_text: str,
    column_map: dict[str, str] | None = None,
    dedupe_by_email: bool = True,
) -> dict[str, Any]:
    """Import CSV rows using column_map {field: csvHeader}."""
    mapping = {**DEFAULT_MAPPING, **(column_map or {})}
    reader = csv.DictReader(io.StringIO(csv_text))
    headers = reader.fieldnames or []

    imported = 0
    updated = 0
    skipped = 0
    errors: list[str] = []
    client_oid = parse_object_id(client_id, "clientId")
    now = utc_now()

    for i, row in enumerate(reader, start=2):
        def cell(field: str) -> str:
            header = mapping.get(field, field)
            return (row.get(header) or "").strip()

        name = cell("name")
        if not name:
            skipped += 1
            errors.append(f"Row {i}: missing name")
            continue

        tags_raw = cell("tags")
        tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
        stage = cell("lifecycleStage").lower() or "lead"
        if stage not in VALID_STAGES:
            stage = "lead"

        email = cell("email")
        custom_fields: dict[str, Any] = {}
        for field, header in mapping.items():
            if field.startswith("custom:") and header in headers:
                custom_fields[field.replace("custom:", "")] = row.get(header, "")

        doc = {
            "clientId": client_oid,
            "name": name,
            "email": email,
            "phone": cell("phone"),
            "whatsapp": cell("whatsapp") or cell("phone"),
            "source": cell("source") or "csv_import",
            "tags": tags,
            "lifecycleStage": stage,
            "score": 0,
            "ownerId": None,
            "lastActivityAt": now,
            "customFields": custom_fields,
            "createdAt": now,
        }

        if dedupe_by_email and email:
            existing = await db.contacts.find_one(
                {"clientId": client_oid, "email": email.lower()}
            )
            if existing:
                await db.contacts.update_one(
                    {"_id": existing["_id"]},
                    {
                        "$set": {
                            "name": name or existing.get("name"),
                            "phone": doc["phone"] or existing.get("phone"),
                            "tags": list(set(existing.get("tags", []) + tags)),
                            "lastActivityAt": now,
                        },
                        "$setOnInsert": {},
                    },
                )
                updated += 1
                continue

        await db.contacts.insert_one(doc)
        imported += 1

    return {
        "imported": imported,
        "updated": updated,
        "skipped": skipped,
        "errors": errors[:20],
        "headers": headers,
        "mappingUsed": mapping,
    }
