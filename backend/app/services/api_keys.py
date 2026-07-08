"""API key generation and verification (server-side storage only)."""

from __future__ import annotations

import hashlib
import secrets

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now


def generate_api_key() -> tuple[str, str, str]:
    """Return (full_key, prefix, hash)."""
    raw = secrets.token_urlsafe(32)
    full = f"nv_{raw}"
    prefix = full[:12]
    key_hash = hashlib.sha256(full.encode()).hexdigest()
    return full, prefix, key_hash


async def verify_api_key(db: AsyncIOMotorDatabase, key: str) -> dict | None:
    if not key.startswith("nv_"):
        return None
    key_hash = hashlib.sha256(key.encode()).hexdigest()
    doc = await db.api_keys.find_one({"keyHash": key_hash, "revoked": {"$ne": True}})
    if doc:
        await db.api_keys.update_one(
            {"_id": doc["_id"]},
            {"$set": {"lastUsedAt": utc_now()}},
        )
    return doc
