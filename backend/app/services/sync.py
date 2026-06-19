"""Pull live metrics from connected integrations and upsert into MongoDB."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.integrations import ga4, google_ads, meta_ads

logger = logging.getLogger(__name__)

FETCHERS = {
    "meta": meta_ads.fetch_metrics,
    "google_ads": google_ads.fetch_metrics,
    "ga4": ga4.fetch_metrics,
}


async def upsert_metric_rows(db: AsyncIOMotorDatabase, rows: list[dict[str, Any]]) -> int:
    count = 0
    for row in rows:
        await db.metrics.update_one(
            {
                "clientId": row["clientId"],
                "date": row["date"],
                "source": row["source"],
            },
            {"$set": row},
            upsert=True,
        )
        count += 1
    return count


async def sync_client_integration(
    db: AsyncIOMotorDatabase,
    integration: dict[str, Any],
) -> int:
    provider = integration.get("provider")
    fetcher = FETCHERS.get(provider)
    if fetcher is None:
        return 0

    client_id = str(integration["clientId"])
    last_sync = integration.get("lastSyncedAt")
    if last_sync is not None and hasattr(last_sync, "date"):
        since = last_sync.date() - timedelta(days=1)
    else:
        since = date.today() - timedelta(days=30)

    try:
        rows = await fetcher(db, client_id, since, integration=integration)
    except Exception:
        logger.exception("Failed to fetch metrics for %s / %s", client_id, provider)
        await db.integrations.update_one(
            {"_id": integration["_id"]},
            {"$set": {"status": "error"}},
        )
        return 0

    count = await upsert_metric_rows(db, rows)
    await db.integrations.update_one(
        {"_id": integration["_id"]},
        {"$set": {"lastSyncedAt": utc_now(), "status": "connected"}},
    )
    return count


async def sync_all(db: AsyncIOMotorDatabase) -> dict[str, Any]:
    """Sync metrics for every connected integration."""
    integrations = await db.integrations.find({"status": "connected"}).to_list(500)
    total_rows = 0
    synced = 0
    errors = 0

    for integration in integrations:
        try:
            rows = await sync_client_integration(db, integration)
            total_rows += rows
            synced += 1
        except Exception:
            logger.exception(
                "Sync failed for integration %s", integration.get("_id")
            )
            errors += 1

    return {
        "integrationsSynced": synced,
        "rowsUpserted": total_rows,
        "errors": errors,
        "totalIntegrations": len(integrations),
    }
