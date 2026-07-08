"""Authentication routes: register, login, refresh, me."""

from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from jose import JWTError
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import (
    COOKIE_ACCESS,
    COOKIE_REFRESH,
    CurrentUser,
    get_optional_user,
)
from app.models.auth import (
    LoginRequest,
    MeResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from app.models.common import utc_now
from app.models.user import UserRead
from app.services.auth import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.utils.crud import serialize_doc

router = APIRouter(prefix="/auth", tags=["auth"])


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


def _user_to_read(user: dict) -> UserRead:
    return UserRead.model_validate(serialize_doc(user))


def _token_payload(user: dict) -> dict:
    return {
        "sub": str(user["_id"]),
        "email": user["email"],
        "role": user["role"],
        "teamId": str(user["teamId"]),
    }


def _build_token_response(user: dict) -> TokenResponse:
    payload = _token_payload(user)
    return TokenResponse(
        accessToken=create_access_token(payload),
        refreshToken=create_refresh_token({"sub": payload["sub"]}),
        user=_user_to_read(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    response: Response,
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: dict | None = Depends(get_optional_user),
) -> TokenResponse:
    user_count = await db.users.count_documents({})

    if user_count > 0:
        if current_user is None or current_user.get("role") != "founder":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only founders can register new users",
            )
        if payload.role in ("founder", "manager") and current_user.get("role") != "founder":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only founders can assign manager or founder roles",
            )

    existing = await db.users.find_one({"email": payload.email.lower()})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    if payload.team_id:
        team_id = ObjectId(payload.team_id)
    elif current_user:
        team_id = current_user["teamId"]
    else:
        team_id = (await db.teams.insert_one({"name": "Novaro", "createdAt": utc_now()})).inserted_id

    role = "founder" if user_count == 0 else payload.role

    doc = {
        "name": payload.name,
        "email": payload.email.lower(),
        "passwordHash": hash_password(payload.password),
        "role": role,
        "teamId": team_id,
        "createdAt": utc_now(),
    }
    result = await db.users.insert_one(doc)
    user = await db.users.find_one({"_id": result.inserted_id})
    assert user is not None
    tokens = _build_token_response(user)
    _set_auth_cookies(response, tokens.access_token, tokens.refresh_token)
    return tokens


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TokenResponse:
    user = await db.users.find_one({"email": payload.email.lower()})
    if user is None or not verify_password(payload.password, user.get("passwordHash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    tokens = _build_token_response(user)
    _set_auth_cookies(response, tokens.access_token, tokens.refresh_token)
    return tokens


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(
    request: Request,
    response: Response,
    body: RefreshRequest | None = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TokenResponse:
    refresh_token = (
        body.refresh_token
        if body and body.refresh_token
        else request.cookies.get(COOKIE_REFRESH)
    )
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Refresh token missing")

    try:
        payload = decode_refresh_token(refresh_token)
        user_id = payload.get("sub")
        if not user_id:
            raise JWTError("Missing subject")
    except JWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid refresh token") from exc

    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")

    tokens = _build_token_response(user)
    _set_auth_cookies(response, tokens.access_token, tokens.refresh_token)
    return tokens


@router.get("/me", response_model=MeResponse)
async def me(current_user: CurrentUser) -> MeResponse:
    return MeResponse(user=_user_to_read(current_user))


@router.get("/team-members")
async def team_members(
    current_user: CurrentUser,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[dict]:
    docs = await db.users.find({"teamId": current_user["teamId"]}).sort("name", 1).to_list(50)
    return [
        {
            "_id": str(d["_id"]),
            "name": d.get("name", ""),
            "email": d.get("email", ""),
            "role": d.get("role", "member"),
        }
        for d in docs
    ]


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_ACCESS, path="/")
    response.delete_cookie(COOKIE_REFRESH, path="/")


@router.get("/google")
async def google_login_start(
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RedirectResponse:
    """Start Google OAuth login (requires GOOGLE_CLIENT_ID/SECRET)."""
    from app.services.google_oauth import begin_google_login

    url = await begin_google_login(db)
    return RedirectResponse(url=url, status_code=302)


@router.get("/google/callback")
async def google_login_callback(
    response: Response,
    code: str = Query(default=""),
    state: str = Query(default=""),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RedirectResponse:
    from app.config import settings
    from app.services.google_oauth import handle_google_login

    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth parameters")
    user = await handle_google_login(db, code=code, state=state)
    tokens = _build_token_response(user)
    _set_auth_cookies(response, tokens.access_token, tokens.refresh_token)
    return RedirectResponse(
        url=f"{settings.frontend_origin.rstrip('/')}/?googleLogin=1",
        status_code=302,
    )
