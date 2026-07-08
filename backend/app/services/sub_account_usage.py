"""Sub-account usage tracking and limit enforcement."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import parse_object_id

_RESOURCE_LABELS = {
    "clients": "clients",
    "workflows": "workflows",
    "funnels": "funnels",
    "ai": "AI calls",
}

_LIMIT_KEYS = {
    "clients": "maxClients",
    "workflows": "maxWorkflows",
    "funnels": "maxFunnels",
    "ai": "maxAiCallsMonthly",
}

_USAGE_KEYS = {
    "clients": "clients",
    "workflows": "workflows",
    "funnels": "funnels",
    "ai": "aiCallsMonth",
}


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


async def check_sub_account_limit(
    db: AsyncIOMotorDatabase,
    sub_account_id: str,
    resource: str,
) -> None:
    """Enforce sub-account usageLimits for clients, workflows, funnels, or AI calls."""
    from fastapi import HTTPException

    if resource not in _RESOURCE_LABELS:
        return

    sub = await db.sub_accounts.find_one({"_id": parse_object_id(sub_account_id)})
    if not sub:
        raise HTTPException(status_code=404, detail="Sub-account not found")

    limits = sub.get("usageLimits") or {}
    usage = await compute_usage(db, sub_account_id)
    limit_key = _LIMIT_KEYS[resource]
    usage_key = _USAGE_KEYS[resource]
    maximum = limits.get(limit_key, 10 if resource == "clients" else 999)
    current = usage[usage_key]

    if current >= maximum:
        label = _RESOURCE_LABELS[resource]
        raise HTTPException(
            status_code=403,
            detail=f"Sub-account {label} limit reached ({maximum}). Upgrade your plan.",
        )


async def check_client_limit(db: AsyncIOMotorDatabase, sub_account_id: str) -> None:
    await check_sub_account_limit(db, sub_account_id, "clients")


async def sub_account_id_for_client(db: AsyncIOMotorDatabase, client_id: str) -> str | None:
    client = await db.clients.find_one({"_id": parse_object_id(client_id)}, {"subAccountId": 1})
    if not client or not client.get("subAccountId"):
        return None
    return str(client["subAccountId"])
