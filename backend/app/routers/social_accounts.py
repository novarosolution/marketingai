"""Connected social accounts (IG/FB/LinkedIn/Google)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import utc_now
from app.models.social_account import SocialAccountRead
from app.services.audit import log_audit
from app.services.crypto import encrypt_token
from app.services.integrations import linkedin_social, meta_social
from app.utils.crud import get_doc_or_404, parse_object_id, serialize_doc

router = APIRouter(prefix="/social/accounts", tags=["social-accounts"])


@router.get("", response_model=list[SocialAccountRead])
async def list_social_accounts(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[SocialAccountRead]:
    cursor = db.social_accounts.find(
        {"clientId": parse_object_id(client_id, "clientId")},
        {"accessToken": 0},
    ).sort("connectedAt", -1)
    return [
        SocialAccountRead.model_validate(serialize_doc(doc))
        async for doc in cursor
    ]


@router.get("/meta/connect")
async def connect_meta(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(require_role("manager")),
) -> RedirectResponse:
    try:
        url = await meta_social.begin_meta_connect(db, client_id)
    except HTTPException as exc:
        if exc.status_code != 503:
            raise
        return RedirectResponse(
            f"{settings.frontend_origin}/social?clientId={client_id}&mockConnected=meta"
        )
    return RedirectResponse(url)


@router.get("/meta/callback")
async def meta_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RedirectResponse:
    result = await meta_social.handle_meta_callback(db, code=code, state=state)
    cid = result.get("clientId", "")
    return RedirectResponse(f"{settings.frontend_origin}/social?connected=meta&clientId={cid}")


@router.get("/linkedin/connect")
async def connect_linkedin(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(require_role("manager")),
) -> RedirectResponse:
    try:
        url = await linkedin_social.begin_linkedin_connect(db, client_id)
    except HTTPException:
        return RedirectResponse(
            f"{settings.frontend_origin}/social?clientId={client_id}&mockConnected=linkedin"
        )
    return RedirectResponse(url)


@router.get("/linkedin/callback")
async def linkedin_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RedirectResponse:
    result = await linkedin_social.handle_linkedin_callback(db, code=code, state=state)
    cid = result.get("clientId", "")
    return RedirectResponse(f"{settings.frontend_origin}/social?connected=linkedin&clientId={cid}")


@router.post("/mock-connect", response_model=list[SocialAccountRead])
async def mock_connect_accounts(
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[SocialAccountRead]:
    """Dev/demo: connect mock IG/FB/LinkedIn/Google accounts without OAuth."""
    client_oid = parse_object_id(client_id, "clientId")
    now = utc_now()
    mock_token = encrypt_token("mock-social-token")
    specs = [
        ("ig", "Instagram — Demo Brand", "ig-demo-1"),
        ("fb", "Facebook Page — Demo Brand", "fb-demo-1"),
        ("linkedin", "LinkedIn — Demo Brand", "li-demo-1"),
        ("google", "Google Business — Demo", "gbp-demo-1"),
    ]
    for platform, name, ext_id in specs:
        await db.social_accounts.update_one(
            {"clientId": client_oid, "platform": platform, "externalId": ext_id},
            {
                "$set": {
                    "displayName": name,
                    "accessToken": mock_token,
                    "status": "connected",
                    "connectedAt": now,
                    "pageId": ext_id if platform == "fb" else "",
                    "igBusinessId": ext_id if platform == "ig" else "",
                },
                "$setOnInsert": {"clientId": client_oid, "platform": platform},
            },
            upsert=True,
        )
    await log_audit(
        db, user=user, action="connect", resource="social_accounts", client_id=client_id
    )
    return await list_social_accounts(client_id=client_id, db=db, _user=user)


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_account(
    account_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    doc = await get_doc_or_404(db.social_accounts, account_id)
    await db.social_accounts.update_one(
        {"_id": parse_object_id(account_id)},
        {"$set": {"status": "disconnected"}, "$unset": {"accessToken": ""}},
    )
    await log_audit(
        db,
        user=user,
        action="disconnect",
        resource="social_accounts",
        resource_id=account_id,
        client_id=str(doc.get("clientId", "")),
    )
