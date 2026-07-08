"""Authentication for client portal users."""

from __future__ import annotations

from typing import Annotated

from bson import ObjectId
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from jose import JWTError
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import COOKIE_ACCESS, bearer_scheme
from app.services.auth import decode_access_token
from app.utils.crud import parse_object_id


async def get_current_client_user(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    token: str | None = None
    if credentials:
        token = credentials.credentials
    elif COOKIE_ACCESS in request.cookies:
        token = request.cookies[COOKIE_ACCESS]

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(token)
        if payload.get("userType") != "client":
            raise HTTPException(status_code=403, detail="Client portal access required")
        user_id = payload.get("sub")
        client_id = payload.get("clientId")
        if not user_id or not client_id:
            raise JWTError("Missing claims")
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc

    user = await db.client_users.find_one({"_id": ObjectId(user_id)})
    if user is None or user.get("status") != "active":
        raise HTTPException(status_code=401, detail="User not found or disabled")

    if str(user.get("clientId")) != str(client_id):
        raise HTTPException(status_code=403, detail="Client scope mismatch")

    client = await db.clients.find_one({"_id": parse_object_id(client_id)})
    if client is None:
        raise HTTPException(status_code=403, detail="Client not found")

    portal = client.get("portalSettings") or {}
    if not portal.get("enabled", True):
        raise HTTPException(status_code=403, detail="Client portal is disabled")

    user["clientId"] = user["clientId"]
    user["userType"] = "client"
    user["role"] = "client"
    return user


ClientPortalUser = Annotated[dict, Depends(get_current_client_user)]
