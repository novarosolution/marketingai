"""Sub-account usage tracking and limit enforcement."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import parse_object_id


async def compute_usage(db: AsyncIOMotorDatabase, sub_account_id: str) -> dict:
    cid = parse_object_id(sub_account_id)
    client_ids = await db.clients.distinct("_id", {"subAccountId": cid})
    if not client_ids:
        return {"clients": 0, "workflows": 0, "funnels": 0, "aiCallsMonth": 0}

    workflows = await db.workflows.count_documents({"clientId": {"$in": client_ids}})
    funnels = await db.funnels.count_documents({"clientId": {"$in": client_ids}})

    month_start = utc_now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    ai_calls = await db.audit_logs.count_documents(
        {
            "clientId": {"$in": client_ids},
            "resource": "ai",
            "at": {"$gte": month_start},
        }
    )

    return {
        "clients": len(client_ids),
        "workflows": workflows,
        "funnels": funnels,
        "aiCallsMonth": ai_calls,
    }


async def check_client_limit(db: AsyncIOMotorDatabase, sub_account_id: str) -> None:
    from fastapi import HTTPException

    sub = await db.sub_accounts.find_one({"_id": parse_object_id(sub_account_id)})
    if not sub:
        raise HTTPException(status_code=404, detail="Sub-account not found")
    limits = sub.get("usageLimits") or {}
    usage = await compute_usage(db, sub_account_id)
    max_clients = limits.get("maxClients", 10)
    if usage["clients"] >= max_clients:
        raise HTTPException(
            status_code=403,
            detail=f"Client limit reached ({max_clients}). Upgrade your plan.",
        )
