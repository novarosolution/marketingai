"""Review monitoring, replies, and review-request outreach."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.review import (
    ReviewRead,
    ReviewReplyCreate,
    ReviewRequestCreate,
    ReviewStatsResponse,
)
from app.services.audit import log_audit
from app.services.review_requests import send_review_request
from app.services.review_stats import get_review_stats
from app.services.review_sync import sync_client_reviews
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("", response_model=PaginatedResponse[ReviewRead])
async def list_reviews(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    source: Literal["google", "fb"] | None = None,
    unreplied_only: bool = Query(False, alias="unrepliedOnly"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[ReviewRead]:
    query: dict = {"clientId": parse_object_id(client_id)}
    if source:
        query["source"] = source
    if unreplied_only:
        query["repliedAt"] = None
    docs, total = await paginate(
        db.reviews, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, ReviewRead)


@router.get("/stats", response_model=ReviewStatsResponse)
async def review_stats(
    client_id: str = Query(..., alias="clientId"),
    days: int = Query(90, ge=7, le=365),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> ReviewStatsResponse:
    data = await get_review_stats(db, client_id, days=days)
    return ReviewStatsResponse.model_validate(data)


@router.post("/sync")
async def sync_reviews(
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    result = await sync_client_reviews(db, client_id)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="reviews",
        resource_id=client_id,
        client_id=client_id,
        meta={"op": "sync", **result},
    )
    return result


@router.post("/{review_id}/reply", response_model=ReviewRead)
async def reply_to_review(
    review_id: str,
    payload: ReviewReplyCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ReviewRead:
    review = await get_doc_or_404(db.reviews, review_id)
    now = utc_now()
    await db.reviews.update_one(
        {"_id": parse_object_id(review_id)},
        {"$set": {"replyText": payload.reply, "repliedAt": now}},
    )
    # Push reply to platform stub
    source = review.get("source", "google")
    await log_audit(
        db,
        user=user,
        action="update",
        resource="reviews",
        resource_id=review_id,
        client_id=str(review.get("clientId", "")),
        meta={"op": "reply", "source": source},
    )
    doc = await get_doc_or_404(db.reviews, review_id)
    return ReviewRead.model_validate(doc)


@router.post("/requests")
async def request_review(
    payload: ReviewRequestCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    results = await send_review_request(
        db,
        client_id=payload.client_id,
        contact_id=payload.contact_id,
        channels=payload.channels,
        trigger=payload.trigger,
        google_link=payload.google_link,
        fb_link=payload.fb_link,
    )
    await log_audit(
        db,
        user=user,
        action="create",
        resource="review_requests",
        resource_id=payload.contact_id,
        client_id=payload.client_id,
        meta={"channels": payload.channels, "trigger": payload.trigger},
    )
    return {"results": results}
