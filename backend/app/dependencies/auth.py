"""Authentication dependencies for FastAPI routes."""

from __future__ import annotations

from typing import Annotated, Callable

from bson import ObjectId
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.models.user import UserRole
from app.services.auth import decode_access_token, role_at_least

bearer_scheme = HTTPBearer(auto_error=False)

COOKIE_ACCESS = "access_token"
COOKIE_REFRESH = "refresh_token"


async def get_current_user(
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
        user_id = payload.get("sub")
        if not user_id:
            raise JWTError("Missing subject")
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    return user


async def get_optional_user(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict | None:
    try:
        return await get_current_user(request, db, credentials)
    except HTTPException:
        return None


def require_role(minimum: UserRole) -> Callable:
    """Require the current user to have at least the given role level."""

    async def checker(user: Annotated[dict, Depends(get_current_user)]) -> dict:
        role: UserRole = user.get("role", "member")
        if not role_at_least(role, minimum):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {minimum} role or higher",
            )
        return user

    return checker


CurrentUser = Annotated[dict, Depends(get_current_user)]
FounderUser = Annotated[dict, Depends(require_role("founder"))]
ManagerUser = Annotated[dict, Depends(require_role("manager"))]
MemberUser = Annotated[dict, Depends(require_role("member"))]
