"""Email campaigns API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.email_campaign import (
    EmailCampaignCreate,
    EmailCampaignRead,
    EmailCampaignSendResult,
    EmailCampaignUpdate,
)
from app.services.audit import log_audit
from app.services.email_campaign_send import send_campaign
from app.services.email_html import compile_blocks_to_html
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/email-campaigns", tags=["email-campaigns"])


@router.get("", response_model=PaginatedResponse[EmailCampaignRead])
async def list_email_campaigns(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[EmailCampaignRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    docs, total = await paginate(
        db.email_campaigns, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, EmailCampaignRead)


@router.post("", response_model=EmailCampaignRead, status_code=status.HTTP_201_CREATED)
async def create_email_campaign(
    payload: EmailCampaignCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailCampaignRead:
    doc = model_to_doc(payload)
    if not doc.get("html") and doc.get("blocks"):
        doc["html"] = compile_blocks_to_html(doc["blocks"])
    doc["createdAt"] = utc_now()
    result = await db.email_campaigns.insert_one(doc)
    cid = str(result.inserted_id)
    await log_audit(
        db, user=user, action="create", resource="email_campaigns",
        resource_id=cid, client_id=payload.client_id,
    )
    return EmailCampaignRead.model_validate(await get_doc_or_404(db.email_campaigns, cid))


@router.get("/{campaign_id}", response_model=EmailCampaignRead)
async def get_email_campaign(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailCampaignRead:
    return EmailCampaignRead.model_validate(
        await get_doc_or_404(db.email_campaigns, campaign_id)
    )


@router.patch("/{campaign_id}", response_model=EmailCampaignRead)
async def update_email_campaign(
    campaign_id: str,
    payload: EmailCampaignUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailCampaignRead:
    existing = await get_doc_or_404(db.email_campaigns, campaign_id)
    if existing.get("status") == "sent" and payload.model_dump(exclude_unset=True):
        raise HTTPException(status_code=400, detail="Cannot edit a sent campaign")
    updates = model_to_doc(payload, exclude_unset=True)
    if updates.get("blocks") and not updates.get("html"):
        updates["html"] = compile_blocks_to_html(updates["blocks"])
    if updates.get("scheduledAt") and updates.get("status") != "sent":
        updates["status"] = "scheduled"
    if updates:
        await db.email_campaigns.update_one(
            {"_id": parse_object_id(campaign_id)}, {"$set": updates}
        )
        await log_audit(
            db, user=user, action="update", resource="email_campaigns",
            resource_id=campaign_id, client_id=str(existing.get("clientId", "")),
        )
    return EmailCampaignRead.model_validate(
        await get_doc_or_404(db.email_campaigns, campaign_id)
    )


@router.post("/{campaign_id}/send", response_model=EmailCampaignSendResult)
async def send_email_campaign(
    campaign_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailCampaignSendResult:
    await get_doc_or_404(db.email_campaigns, campaign_id)
    sent, skipped, errors = await send_campaign(db, campaign_id)
    await log_audit(
        db, user=user, action="update", resource="email_campaigns",
        resource_id=campaign_id, meta={"action": "send", "sent": sent},
    )
    return EmailCampaignSendResult(
        campaignId=campaign_id, sent=sent, skipped=skipped, errors=errors
    )


@router.delete("/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_email_campaign(
    campaign_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.email_campaigns, campaign_id)
    if existing.get("status") == "sent":
        raise HTTPException(status_code=400, detail="Cannot delete a sent campaign")
    await db.email_campaigns.delete_one({"_id": parse_object_id(campaign_id)})
    await log_audit(
        db, user=user, action="delete", resource="email_campaigns",
        resource_id=campaign_id, client_id=str(existing.get("clientId", "")),
    )
