"""Google OAuth helpers — login and Business Profile connect."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.crypto import encrypt_token
from app.services.integrations.base import new_state, pop_oauth_state, save_oauth_state
from app.utils.crud import parse_object_id

GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO = "https://www.googleapis.com/oauth2/v2/userinfo"

LOGIN_SCOPES = "openid email profile"
GBP_SCOPES = "https://www.googleapis.com/auth/business.manage"


def _login_redirect_uri() -> str:
    return f"{settings.api_base_url.rstrip('/')}/api/auth/google/callback"


def _gbp_redirect_uri() -> str:
    return f"{settings.api_base_url.rstrip('/')}/api/integrations/google_business/callback"


async def begin_google_login(db: AsyncIOMotorDatabase) -> str:
    if not settings.google_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth not configured — use email/password login",
        )
    state = new_state()
    await save_oauth_state(db, state=state, client_id="", provider="google_login", account_id="")
    params = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": _login_redirect_uri(),
            "response_type": "code",
            "scope": LOGIN_SCOPES,
            "access_type": "online",
            "prompt": "select_account",
            "state": state,
        }
    )
    return f"{GOOGLE_AUTH}?{params}"


async def handle_google_login(db: AsyncIOMotorDatabase, *, code: str, state: str) -> dict:
    oauth = await pop_oauth_state(db, state)
    if oauth is None:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")

    tokens = await _exchange_code(code, redirect_uri=_login_redirect_uri())
    access_token = tokens.get("access_token", "")
    if not access_token:
        raise HTTPException(status_code=400, detail="Google token exchange failed")

    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.get(
            GOOGLE_USERINFO,
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if res.status_code >= 400:
        raise HTTPException(status_code=400, detail="Failed to fetch Google profile")
    profile = res.json()
    email = (profile.get("email") or "").lower()
    if not email:
        raise HTTPException(status_code=400, detail="Google account has no email")

    user = await db.users.find_one({"email": email})
    if not user:
        raise HTTPException(
            status_code=403,
            detail="No Novaro account for this Google email. Ask your founder to invite you.",
        )
    return user


async def begin_gbp_connect(db: AsyncIOMotorDatabase, client_id: str) -> str:
    if not settings.google_configured():
        raise HTTPException(status_code=503, detail="Google OAuth not configured")
    state = new_state()
    await save_oauth_state(
        db, state=state, client_id=client_id, provider="google_business", account_id=""
    )
    params = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": _gbp_redirect_uri(),
            "response_type": "code",
            "scope": GBP_SCOPES,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
    )
    return f"{GOOGLE_AUTH}?{params}"


async def handle_gbp_callback(
    db: AsyncIOMotorDatabase, *, code: str, state: str
) -> dict[str, Any]:
    oauth = await pop_oauth_state(db, state)
    if oauth is None:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")

    client_id = oauth["clientId"]
    tokens = await _exchange_code(code, redirect_uri=_gbp_redirect_uri())
    access = tokens.get("access_token", "")
    refresh = tokens.get("refresh_token", "")
    if not access:
        raise HTTPException(status_code=400, detail="Google token exchange failed")

    encrypted_access = encrypt_token(access)
    encrypted_refresh = encrypt_token(refresh) if refresh else ""
    now = utc_now()
    client_oid = parse_object_id(client_id)

    await db.integrations.update_one(
        {"clientId": client_oid, "provider": "google_business"},
        {
            "$set": {
                "accessToken": encrypted_access,
                "refreshToken": encrypted_refresh,
                "status": "connected",
                "connectedAt": now,
                "updatedAt": now,
            },
            "$setOnInsert": {"clientId": client_oid, "provider": "google_business"},
        },
        upsert=True,
    )

    await db.gbp_profiles.update_one(
        {"clientId": client_oid},
        {
            "$set": {"accessToken": encrypted_access, "updatedAt": now},
            "$setOnInsert": {
                "clientId": client_oid,
                "gbpAccountId": "",
                "locationName": "",
                "posts": [],
                "reviews": [],
                "insights": {"views": 0, "searches": 0, "actions": 0, "period": "28d"},
            },
        },
        upsert=True,
    )

    return {"clientId": client_id, "provider": "google_business", "status": "connected"}


async def _exchange_code(code: str, *, redirect_uri: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            GOOGLE_TOKEN,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
    if res.status_code >= 400:
        raise HTTPException(status_code=400, detail=res.text[:300])
    return res.json()
