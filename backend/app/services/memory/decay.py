"""Memory decay and conflict resolution."""

from __future__ import annotations

from datetime import datetime, timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.memory.store import COLLECTION, _coll
from app.utils.crud import parse_object_id

STALE_DAYS = 90
ARCHIVE_IMPORTANCE = 0.25


async def apply_memory_decay(db: AsyncIOMotorDatabase, *, team_id) -> int:
    """Archive stale, low-importance, unused memories."""
    cutoff = utc_now() - timedelta(days=STALE_DAYS)
    result = await _coll(db).update_many(
        {
            "teamId": parse_object_id(team_id),
            "status": "active",
            "pinned": {"$ne": True},
            "importance": {"$lt": ARCHIVE_IMPORTANCE},
            "$or": [
                {"lastUsedAt": {"$lt": cutoff}},
                {"lastUsedAt": None, "createdAt": {"$lt": cutoff}},
            ],
        },
        {"$set": {"status": "archived", "updatedAt": utc_now()}},
    )
    return result.modified_count


async def resolve_conflict(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    keep_id: str,
    discard_id: str,
) -> None:
    """Keep one memory, archive the conflicting one."""
    now = utc_now()
    team_oid = parse_object_id(team_id)
    await _coll(db).update_one(
        {"_id": parse_object_id(keep_id), "teamId": team_oid},
        {"$set": {"conflictWith": None, "updatedAt": now}},
    )
    await _coll(db).update_one(
        {"_id": parse_object_id(discard_id), "teamId": team_oid},
        {"$set": {"status": "archived", "conflictWith": None, "updatedAt": now}},
    )
