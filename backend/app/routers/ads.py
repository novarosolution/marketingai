"""Paid ads management — sync, pacing, pause/budget actions."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.ad_account import AdAccountRead
from app.models.ad_campaign import AdBudgetUpdate, AdCampaignRead, ConfirmAction
from app.models.ad_creative import AdCreativeRead
from app.models.ad_set import AdSetRead
from app.models.common import PaginatedResponse
from app.services.ad_actions import (
    pause_ad_set,
    pause_campaign,
    resume_campaign,
    update_ad_set_budget,
    update_campaign_budget,
)
from app.services.ad_pacing import compute_pacing, list_pacing_alerts
from app.services.ad_sync import sync_client_ads
from app.services.audit import log_audit
from app.utils.crud import build_paginated_response, get_doc_or_404, paginate, parse_object_id

router = APIRouter(prefix="/ads", tags=["ads"])


@router.get("/accounts", response_model=list[AdAccountRead])
async def list_ad_accounts(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[AdAccountRead]:
    docs = await db.ad_accounts.find({"clientId": parse_object_id(client_id)}).to_list(20)
    return [AdAccountRead.model_validate(d) for d in docs]


@router.get("/campaigns", response_model=PaginatedResponse[AdCampaignRead])
async def list_ad_campaigns(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    status_filter: Literal["active", "paused", "ended"] | None = Query(None, alias="status"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[AdCampaignRead]:
    query: dict = {"clientId": parse_object_id(client_id)}
    if status_filter:
        query["status"] = status_filter
    docs, total = await paginate(
        db.ad_campaigns, query, page, page_size, sort=[("spend", -1), ("name", 1)]
    )
    return build_paginated_response(docs, total, page, page_size, AdCampaignRead)


@router.get("/campaigns/{campaign_id}", response_model=AdCampaignRead)
async def get_ad_campaign(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AdCampaignRead:
    doc = await get_doc_or_404(db.ad_campaigns, campaign_id)
    return AdCampaignRead.model_validate(doc)


@router.get("/ad-sets", response_model=PaginatedResponse[AdSetRead])
async def list_ad_sets(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    campaign_id: str | None = Query(None, alias="campaignId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[AdSetRead]:
    query: dict = {"clientId": parse_object_id(client_id)}
    if campaign_id:
        query["adCampaignId"] = parse_object_id(campaign_id)
    docs, total = await paginate(
        db.ad_sets, query, page, page_size, sort=[("spend", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, AdSetRead)


@router.get("/creatives", response_model=PaginatedResponse[AdCreativeRead])
async def list_ad_creatives(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    ad_set_id: str | None = Query(None, alias="adSetId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[AdCreativeRead]:
    query: dict = {"clientId": parse_object_id(client_id)}
    if ad_set_id:
        query["adSetId"] = parse_object_id(ad_set_id)
    docs, total = await paginate(db.ad_creatives, query, page, page_size)
    return build_paginated_response(docs, total, page, page_size, AdCreativeRead)


@router.post("/sync")
async def sync_ads(
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    result = await sync_client_ads(db, client_id)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="ad_campaigns",
        resource_id=client_id,
        client_id=client_id,
        meta={"op": "sync"},
    )
    return result


@router.get("/pacing")
async def get_pacing(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[dict]:
    alerts = await list_pacing_alerts(db, client_id)
    return alerts


@router.get("/campaigns/{campaign_id}/pacing")
async def get_campaign_pacing(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    camp = await get_doc_or_404(db.ad_campaigns, campaign_id)
    pacing = compute_pacing(
        daily_budget=camp.get("dailyBudget", 0),
        spend=camp.get("spend", 0),
        start_date=camp.get("startDate"),
        end_date=camp.get("endDate"),
    )
    return {"campaignId": campaign_id, "name": camp.get("name"), "pacing": pacing}


@router.post("/campaigns/{campaign_id}/pause")
async def pause_ad_campaign(
    campaign_id: str,
    payload: ConfirmAction,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    result = await pause_campaign(db, campaign_id, confirm=payload.confirm)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="ad_campaigns",
        resource_id=campaign_id,
        meta={"op": "pause"},
    )
    return result


@router.post("/campaigns/{campaign_id}/resume")
async def resume_ad_campaign(
    campaign_id: str,
    payload: ConfirmAction,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    result = await resume_campaign(db, campaign_id, confirm=payload.confirm)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="ad_campaigns",
        resource_id=campaign_id,
        meta={"op": "resume"},
    )
    return result


@router.patch("/campaigns/{campaign_id}/budget")
async def patch_campaign_budget(
    campaign_id: str,
    payload: AdBudgetUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    if payload.daily_budget is None and payload.lifetime_budget is None:
        raise HTTPException(status_code=400, detail="Provide dailyBudget or lifetimeBudget")
    result = await update_campaign_budget(
        db,
        campaign_id,
        daily_budget=payload.daily_budget,
        lifetime_budget=payload.lifetime_budget,
        confirm=payload.confirm,
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="ad_campaigns",
        resource_id=campaign_id,
        meta={"op": "budget"},
    )
    return result


@router.post("/ad-sets/{ad_set_id}/pause")
async def pause_ad_set_route(
    ad_set_id: str,
    payload: ConfirmAction,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    result = await pause_ad_set(db, ad_set_id, confirm=payload.confirm)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="ad_sets",
        resource_id=ad_set_id,
        meta={"op": "pause"},
    )
    return result


@router.patch("/ad-sets/{ad_set_id}/budget")
async def patch_ad_set_budget(
    ad_set_id: str,
    payload: AdBudgetUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    if payload.daily_budget is None:
        raise HTTPException(status_code=400, detail="dailyBudget required")
    result = await update_ad_set_budget(
        db, ad_set_id, daily_budget=payload.daily_budget, confirm=payload.confirm
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="ad_sets",
        resource_id=ad_set_id,
        meta={"op": "budget"},
    )
    return result
