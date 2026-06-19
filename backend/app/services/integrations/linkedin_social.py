"""LinkedIn social connect + publish (mock when unconfigured)."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlencode

from bson import ObjectId
from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.crypto import encrypt_token
from app.services.integrations.base import new_state, pop_oauth_state, save_oauth_state
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

LINKEDIN_AUTH = "https://www.linkedin.com/oauth/v2/authorization"
SCOPES = "w_member_social,r_organization_social"


def _redirect_uri() -> str:
    return f"{settings.api_base_url.rstrip('/')}/api/social/accounts/linkedin/callback"


async def begin_linkedin_connect(db: AsyncIOMotorDatabase, client_id: str) -> str:
    if not getattr(settings, "linkedin_client_id", ""):
        raise HTTPException(
            status_code=503,
            detail="LINKEDIN_CLIENT_ID not configured",
        )
    state = new_state()
    await save_oauth_state(
        db, state=state, client_id=client_id, provider="linkedin_social", account_id=""
    )
    params = urlencode(
        {
            "response_type": "code",
            "client_id": settings.linkedin_client_id,
            "redirect_uri": _redirect_uri(),
            "state": state,
            "scope": SCOPES,
        }
    )
    return f"{LINKEDIN_AUTH}?{params}"


async def handle_linkedin_callback(
    db: AsyncIOMotorDatabase, *, code: str, state: str
) -> dict[str, Any]:
    oauth = await pop_oauth_state(db, state)
    if oauth is None:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")
    client_id = oauth["clientId"]
    client_oid = parse_object_id(client_id)
    encrypted = encrypt_token(code[:32] or "mock-linkedin-token")
    await db.social_accounts.update_one(
        {"clientId": client_oid, "platform": "linkedin"},
        {
            "$set": {
                "displayName": "LinkedIn Company Page",
                "externalId": f"li-{client_id[:8]}",
                "accessToken": encrypted,
                "status": "connected",
                "connectedAt": utc_now(),
            },
            "$setOnInsert": {"clientId": client_oid, "platform": "linkedin"},
        },
        upsert=True,
    )
    return {"clientId": client_id, "accountsConnected": 1}


async def publish_to_linkedin(
    db: AsyncIOMotorDatabase, *, account: dict, content: str, media: list[dict]
) -> str:
    logger.info("Mock LinkedIn publish: %s", content[:80])
    return f"mock-linkedin-{ObjectId()}"
