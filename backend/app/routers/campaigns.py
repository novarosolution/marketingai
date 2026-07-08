from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.campaign import CampaignCreate, CampaignRead, CampaignUpdate
from app.models.common import PaginatedResponse
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.get("", response_model=PaginatedResponse[CampaignRead])
async def list_campaigns(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    status_filter: Literal["draft", "live", "optimizing", "ended"] | None = Query(
        None, alias="status"
    ),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[CampaignRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    if status_filter:
        query["status"] = status_filter

    docs, total = await paginate(
        db.campaigns, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, CampaignRead)


@router.post("", response_model=CampaignRead, status_code=status.HTTP_201_CREATED)
async def create_campaign(
    payload: CampaignCreate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CampaignRead:
    from app.models.common import utc_now

    doc = model_to_doc(payload)
    doc["createdAt"] = utc_now()
    result = await db.campaigns.insert_one(doc)
    created = await get_doc_or_404(db.campaigns, str(result.inserted_id))
    return CampaignRead.model_validate(created)


@router.get("/{campaign_id}", response_model=CampaignRead)
async def get_campaign(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CampaignRead:
    doc = await get_doc_or_404(db.campaigns, campaign_id)
    return CampaignRead.model_validate(doc)


@router.patch("/{campaign_id}", response_model=CampaignRead)
async def update_campaign(
    campaign_id: str,
    payload: CampaignUpdate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CampaignRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        doc = await get_doc_or_404(db.campaigns, campaign_id)
        return CampaignRead.model_validate(doc)

    await db.campaigns.update_one(
        {"_id": parse_object_id(campaign_id)},
        {"$set": updates},
    )
    doc = await get_doc_or_404(db.campaigns, campaign_id)
    return CampaignRead.model_validate(doc)


@router.delete("/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_campaign(
    campaign_id: str,
    _user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    result = await db.campaigns.delete_one({"_id": parse_object_id(campaign_id)})
    if result.deleted_count == 0:
        await get_doc_or_404(db.campaigns, campaign_id)
