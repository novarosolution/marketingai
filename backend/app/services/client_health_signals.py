"""Shared client health signal helpers."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id


async def last_activity_at(db: AsyncIOMotorDatabase, client_id: str) -> str | None:
    cid = parse_object_id(client_id)
    candidates: list = []

    latest_activity = await db.activities.find_one(
        {"clientId": cid}, sort=[("at", -1)], projection={"at": 1}
    )
    if latest_activity and latest_activity.get("at"):
        candidates.append(latest_activity["at"])

    latest_audit = await db.audit_logs.find_one(
        {"clientId": cid}, sort=[("at", -1)], projection={"at": 1}
    )
    if latest_audit and latest_audit.get("at"):
        candidates.append(latest_audit["at"])

    if not candidates:
        return None
    return max(candidates).isoformat()
