"""DPDP — client-wide data export and erasure across all modules."""

from __future__ import annotations

import json
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.demo_clients import CLIENT_SCOPED_COLLECTIONS
from app.utils.crud import get_doc_or_404, parse_object_id


def _serialize(doc: dict) -> dict:
    out: dict[str, Any] = {}
    for k, v in doc.items():
        if isinstance(v, ObjectId):
            out[k] = str(v)
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


async def export_client_data(db: AsyncIOMotorDatabase, client_id: str) -> dict[str, Any]:
    """Export all data for a client (DPDP data portability)."""
    client = await get_doc_or_404(db.clients, client_id)
    cid = parse_object_id(client_id)
    payload: dict[str, Any] = {
        "exportedAt": utc_now().isoformat(),
        "client": _serialize(client),
        "collections": {},
    }

    for collection_name, field in CLIENT_SCOPED_COLLECTIONS:
        coll = getattr(db, collection_name, None)
        if coll is None:
            continue
        docs = await coll.find({field: cid}).to_list(5000)
        payload["collections"][collection_name] = [_serialize(d) for d in docs]

    return payload


def export_client_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, default=str)


async def erase_client_data(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    reason: str = "DPDP erasure request",
    user_id: ObjectId | None = None,
) -> dict[str, int | str]:
    """Right to erasure — delete all client-scoped records."""
    await get_doc_or_404(db.clients, client_id)
    cid = parse_object_id(client_id)
    deleted: dict[str, int] = {}

    for collection_name, field in CLIENT_SCOPED_COLLECTIONS:
        coll = getattr(db, collection_name, None)
        if coll is None:
            continue
        result = await coll.delete_many({field: cid})
        if result.deleted_count:
            deleted[collection_name] = result.deleted_count

    await db.clients.delete_one({"_id": cid})

    await db.audit_logs.insert_one(
        {
            "clientId": cid,
            "userId": user_id,
            "action": "dpdp_erase",
            "resource": "clients",
            "resourceId": client_id,
            "at": utc_now(),
            "meta": {"reason": reason, "deleted": deleted, "anonymized": True},
        }
    )

    return {"status": "erased", "clientId": client_id, "deleted": deleted}
