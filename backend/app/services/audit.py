"""Audit log for write operations."""

from __future__ import annotations

from typing import Any, Literal

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import parse_object_id

AuditAction = Literal[
    "create",
    "update",
    "delete",
    "import",
    "export",
    "erase",
    "dpdp_erase",
    "connect",
    "disconnect",
    "execute",
    "send",
    "approve",
    "reject",
]


async def log_audit(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    action: AuditAction,
    resource: str,
    resource_id: str,
    client_id: str | None = None,
    meta: dict[str, Any] | None = None,
) -> None:
    doc: dict[str, Any] = {
        "userId": user["_id"],
        "userName": user.get("name", user.get("email", "")),
        "action": action,
        "resource": resource,
        "resourceId": resource_id,
        "meta": meta or {},
        "at": utc_now(),
    }
    if client_id:
        doc["clientId"] = parse_object_id(client_id, "clientId")
    await db.audit_logs.insert_one(doc)
