"""Client setup wizard API — guided onboarding with resumable steps."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.client_setup_wizard import (
    PaletteExtractRequest,
    PaletteExtractResponse,
    PortalWizardInvite,
    SetupWizardCreateRequest,
    SetupWizardFinishResponse,
    SetupWizardInProgressItem,
    SetupWizardRead,
    SetupWizardStepSaveRequest,
    WebsiteSuggestRequest,
    WebsiteSuggestResponse,
)
from app.models.common import PaginatedResponse
from app.services.audit import log_audit
from app.services.auth import hash_password
from app.services.client_access import assert_client_in_team
from app.services.client_setup_wizard import (
    build_wizard_read,
    create_wizard_client,
    extract_palette_from_asset,
    finish_wizard,
    list_in_progress,
    save_wizard_step,
    start_rerun,
    suggest_audience_from_profile,
    suggest_from_website,
    suggest_offerings_from_profile,
    suggest_voice_from_profile,
)
from app.services.sub_account_usage import check_client_limit
from app.models.common import utc_now
from app.utils.crud import get_doc_or_404, parse_object_id

router = APIRouter(prefix="/clients/setup-wizard", tags=["client-setup-wizard"])


@router.get("/in-progress", response_model=list[SetupWizardInProgressItem])
async def wizard_in_progress(
    sub_account_id: str | None = Query(None, alias="subAccountId"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[SetupWizardInProgressItem]:
    items = await list_in_progress(db, team_id=user["teamId"], sub_account_id=sub_account_id)
    return [SetupWizardInProgressItem.model_validate(i) for i in items]


@router.post("", response_model=SetupWizardRead, status_code=status.HTTP_201_CREATED)
async def wizard_create_client(
    payload: SetupWizardCreateRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SetupWizardRead:
    """Step 1 — create client in onboarding status and start wizard."""
    from app.services.billing import check_usage_limits
    from app.utils.crud import get_doc_or_404 as get_sub

    sub = await get_sub(db.sub_accounts, payload.sub_account_id)
    if str(sub.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=403, detail="Invalid sub-account")
    await check_client_limit(db, payload.sub_account_id)
    await check_usage_limits(db, user["teamId"], resource="clients")

    created = await create_wizard_client(
        db,
        team_id=user["teamId"],
        sub_account_id=payload.sub_account_id,
        basics=payload.basics,
    )
    client_id = str(created["_id"])
    await log_audit(
        db,
        user=user,
        action="create",
        resource="clients",
        resource_id=client_id,
        client_id=client_id,
        meta={"wizard": True},
    )
    return build_wizard_read(created)


@router.get("/{client_id}", response_model=SetupWizardRead)
async def wizard_get_state(
    client_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SetupWizardRead:
    doc = await assert_client_in_team(db, user, client_id)
    return build_wizard_read(doc)


@router.post("/{client_id}/rerun", response_model=SetupWizardRead)
async def wizard_rerun(
    client_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SetupWizardRead:
    await assert_client_in_team(db, user, client_id)
    updated = await start_rerun(db, client_id)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="clients",
        resource_id=client_id,
        client_id=client_id,
        meta={"wizardRerun": True},
    )
    return build_wizard_read(updated)


@router.put("/{client_id}/step", response_model=SetupWizardRead)
async def wizard_save_step(
    client_id: str,
    payload: SetupWizardStepSaveRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SetupWizardRead:
    await assert_client_in_team(db, user, client_id)

    if payload.step == "portal" and payload.portal_user and not payload.portal_skipped:
        invite = payload.portal_user
        existing = await db.client_users.find_one({"email": invite.email.lower()})
        if existing:
            raise HTTPException(status_code=400, detail="Portal email already registered")
        client = await get_doc_or_404(db.clients, client_id)
        client_oid = parse_object_id(client_id)
        now = utc_now()
        await db.client_users.insert_one(
            {
                "name": invite.name,
                "email": invite.email.lower(),
                "passwordHash": hash_password(invite.password),
                "clientId": client_oid,
                "role": invite.role,
                "status": "active",
                "createdAt": now,
            }
        )
        portal = dict(client.get("portalSettings") or {})
        portal.setdefault("enabled", True)
        portal.setdefault("slug", client.get("name", "client").lower().replace(" ", "-")[:40])
        portal.setdefault(
            "branding",
            {
                "brandName": (client.get("brandProfile") or {}).get("brandName") or client.get("name"),
                "accentColor": "#2a6bff",
                "logoUrl": "",
            },
        )
        await db.clients.update_one(
            {"_id": client_oid},
            {"$set": {"portalSettings": portal}},
        )

    updated = await save_wizard_step(
        db,
        client_id,
        step=payload.step,
        basics=payload.basics,
        brand_profile=payload.brand_profile,
        brand_notes=payload.brand_notes,
        connect_skipped=payload.connect_skipped,
        portal_skipped=payload.portal_skipped,
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="clients",
        resource_id=client_id,
        client_id=client_id,
        meta={"wizardStep": payload.step},
    )
    return build_wizard_read(updated)


@router.post("/{client_id}/suggest/website", response_model=WebsiteSuggestResponse)
async def wizard_suggest_website(
    client_id: str,
    payload: WebsiteSuggestRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WebsiteSuggestResponse:
    await assert_client_in_team(db, user, client_id)
    return await suggest_from_website(db, client_id, payload.website_url)


@router.post("/{client_id}/suggest/offerings")
async def wizard_suggest_offerings(
    client_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    await assert_client_in_team(db, user, client_id)
    offerings = await suggest_offerings_from_profile(db, client_id)
    return {"suggestionId": client_id, "offerings": offerings}


@router.post("/{client_id}/suggest/audience")
async def wizard_suggest_audience(
    client_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    await assert_client_in_team(db, user, client_id)
    return await suggest_audience_from_profile(db, client_id)


@router.post("/{client_id}/suggest/voice")
async def wizard_suggest_voice(
    client_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    await assert_client_in_team(db, user, client_id)
    return await suggest_voice_from_profile(db, client_id)


@router.post("/{client_id}/extract-palette", response_model=PaletteExtractResponse)
async def wizard_extract_palette(
    client_id: str,
    payload: PaletteExtractRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PaletteExtractResponse:
    await assert_client_in_team(db, user, client_id)
    asset = await get_doc_or_404(db.assets, payload.asset_id)
    if str(asset.get("clientId")) != client_id:
        raise HTTPException(status_code=403, detail="Asset belongs to another client")
    colors = await extract_palette_from_asset(db, payload.asset_id)
    return PaletteExtractResponse(colors=colors)


@router.post("/{client_id}/finish", response_model=SetupWizardFinishResponse)
async def wizard_finish(
    client_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SetupWizardFinishResponse:
    await assert_client_in_team(db, user, client_id)
    result = await finish_wizard(db, client_id, user)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="clients",
        resource_id=client_id,
        client_id=client_id,
        meta={"wizardFinish": True, **result},
    )
    return SetupWizardFinishResponse.model_validate(result)
