"""AI call limits and usage logging."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.billing import check_client_resource_limits, check_usage_limits
from app.services.sub_account_usage import check_sub_account_limit, sub_account_id_for_client
from app.utils.crud import parse_object_id


async def enforce_ai_limits(
    db: AsyncIOMotorDatabase,
    team_id,
    client_id: str | None,
) -> None:
    """Team, sub-account, and per-client AI caps before an AI request."""
    await check_usage_limits(db, team_id, resource="ai")
    if not client_id:
        return
    await check_client_resource_limits(db, team_id, client_id, resource="ai")
    sub_id = await sub_account_id_for_client(db, client_id)
    if sub_id:
        await check_sub_account_limit(db, sub_id, "ai")


async def log_ai_call(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    client_id: str | None = None,
    endpoint: str = "chat",
) -> None:
    """Record one AI call for billing and usage dashboards."""
    doc: dict = {
        "userId": user["_id"],
        "userName": user.get("name", user.get("email", "")),
        "action": "execute",
        "resource": "ai",
        "resourceId": endpoint,
        "at": utc_now(),
        "meta": {"endpoint": endpoint},
    }
    if client_id:
        doc["clientId"] = parse_object_id(client_id)
    await db.audit_logs.insert_one(doc)
