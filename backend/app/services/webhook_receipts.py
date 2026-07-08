"""Track inbound webhook POST receipts for setup readiness."""

from __future__ import annotations

from datetime import datetime

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now

WEBHOOK_RECEIPTS_COLLECTION = "webhook_receipts"


async def record_webhook_receipt(
    db: AsyncIOMotorDatabase,
    *,
    webhook_id: str,
    provider: str,
    method: str = "POST",
) -> None:
    now = utc_now()
    await db.webhook_receipts.update_one(
        {"webhookId": webhook_id},
        {
            "$set": {
                "webhookId": webhook_id,
                "provider": provider,
                "method": method,
                "lastReceivedAt": now,
                "updatedAt": now,
            },
            "$inc": {"count": 1},
            "$setOnInsert": {"firstReceivedAt": now},
        },
        upsert=True,
    )


async def get_webhook_receipts(db: AsyncIOMotorDatabase) -> dict[str, datetime | None]:
    cursor = db.webhook_receipts.find({}, {"webhookId": 1, "lastReceivedAt": 1})
    rows = await cursor.to_list(50)
    return {row["webhookId"]: row.get("lastReceivedAt") for row in rows}
