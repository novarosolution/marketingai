"""Client portal authentication."""

from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from jose import JWTError
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import COOKIE_ACCESS, COOKIE_REFRESH
from app.dependencies.portal_auth import ClientPortalUser
from app.models.auth import LoginRequest, MeResponse, RefreshRequest, TokenResponse
from app.models.common import utc_now
from app.models.user import UserRead
from app.services.auth import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    verify_password,
)
from app.utils.crud import serialize_doc

router = APIRouter(prefix="/auth/portal", tags=["portal-auth"])


def _set_auth_cookies(response: Response, access: str, refresh: str) -> None:
    from app.config import settings

    cookie_opts = {
        "httponly": True,
        "samesite": "lax",
        "secure": settings.cookie_secure,
        "path": "/",
    }
    response.set_cookie(COOKIE_ACCESS, access, max_age=15 * 60, **cookie_opts)
    response.set_cookie(COOKIE_REFRESH, refresh, max_age=7 * 24 * 3600, **cookie_opts)


def _client_user_to_read(user: dict) -> UserRead:
    return UserRead.model_validate(
        {
            "_id": str(user["_id"]),
            "name": user["name"],
            "email": user["email"],
            "role": "client",
            "teamId": str(user.get("clientId", "")),
            "clientId": str(user["clientId"]),
            "userType": "client",
            "createdAt": user.get("createdAt"),
        }
    )


def _token_payload(user: dict) -> dict:
    return {
        "sub": str(user["_id"]),
        "email": user["email"],
        "role": "client",
        "userType": "client",
        "clientId": str(user["clientId"]),
    }


@router.post("/login", response_model=TokenResponse)
async def portal_login(
    payload: LoginRequest,
    response: Response,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TokenResponse:
    user = await db.client_users.find_one({"email": payload.email.lower(), "status": "active"})
    if user is None or not verify_password(payload.password, user.get("passwordHash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    client = await db.clients.find_one({"_id": user["clientId"]})
    portal = (client or {}).get("portalSettings") or {}
    if not portal.get("enabled", True):
        raise HTTPException(status_code=403, detail="Client portal is disabled")

    await db.client_users.update_one(
        {"_id": user["_id"]},
        {"$set": {"lastLoginAt": utc_now()}},
    )

    token_data = _token_payload(user)
    tokens = TokenResponse(
        accessToken=create_access_token(token_data),
        refreshToken=create_refresh_token({"sub": token_data["sub"], "userType": "client"}),
        user=_client_user_to_read(user),
    )
    _set_auth_cookies(response, tokens.access_token, tokens.refresh_token)
    return tokens


@router.post("/refresh", response_model=TokenResponse)
async def portal_refresh(
    request: Request,
    response: Response,
    body: RefreshRequest | None = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TokenResponse:
    refresh_token = (
        body.refresh_token if body and body.refresh_token else request.cookies.get(COOKIE_REFRESH)
    )
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Refresh token missing")

    try:
        payload = decode_refresh_token(refresh_token)
        if payload.get("userType") != "client":
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        user_id = payload.get("sub")
        if not user_id:
            raise JWTError("Missing subject")
    except JWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid refresh token") from exc

    user = await db.client_users.find_one({"_id": ObjectId(user_id), "status": "active"})
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")

    token_data = _token_payload(user)
    tokens = TokenResponse(
        accessToken=create_access_token(token_data),
        refreshToken=create_refresh_token({"sub": token_data["sub"], "userType": "client"}),
        user=_client_user_to_read(serialize_doc(user) or user),
    )
    _set_auth_cookies(response, tokens.access_token, tokens.refresh_token)
    return tokens


@router.get("/me", response_model=MeResponse)
async def portal_me(user: ClientPortalUser) -> MeResponse:
    return MeResponse(user=_client_user_to_read(user))
