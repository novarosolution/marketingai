from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.ad_campaign import ConfirmAction
from app.models.common import PaginatedResponse, utc_now
from app.models.insight import ApprovalNote, InsightCreate, InsightRead, InsightUpdate
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("", response_model=PaginatedResponse[InsightRead])
async def list_insights(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    type_filter: Literal["good", "warn", "act"] | None = Query(None, alias="type"),
    approval_status: Literal["none", "pending", "approved", "rejected"] | None = Query(
        None, alias="approvalStatus"
    ),
    category: str | None = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[InsightRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    if type_filter:
        query["type"] = type_filter
    if approval_status:
        query["approval.status"] = approval_status
    if category:
        query["category"] = category

    docs, total = await paginate(
        db.insights, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, InsightRead)


@router.post("", response_model=InsightRead, status_code=status.HTTP_201_CREATED)
async def create_insight(
    payload: InsightCreate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> InsightRead:
    from app.models.common import utc_now

    doc = model_to_doc(payload)
    doc["createdAt"] = utc_now()
    result = await db.insights.insert_one(doc)
    created = await get_doc_or_404(db.insights, str(result.inserted_id))
    return InsightRead.model_validate(created)


@router.get("/{insight_id}", response_model=InsightRead)
async def get_insight(
    insight_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> InsightRead:
    doc = await get_doc_or_404(db.insights, insight_id)
    return InsightRead.model_validate(doc)


@router.patch("/{insight_id}", response_model=InsightRead)
async def update_insight(
    insight_id: str,
    payload: InsightUpdate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> InsightRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        doc = await get_doc_or_404(db.insights, insight_id)
        return InsightRead.model_validate(doc)

    await db.insights.update_one(
        {"_id": parse_object_id(insight_id)},
        {"$set": updates},
    )
    doc = await get_doc_or_404(db.insights, insight_id)
    return InsightRead.model_validate(doc)


@router.delete("/{insight_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_insight(
    insight_id: str,
    _user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    result = await db.insights.delete_one({"_id": parse_object_id(insight_id)})
    if result.deleted_count == 0:
        await get_doc_or_404(db.insights, insight_id)


@router.post("/{insight_id}/approve", response_model=InsightRead)
async def approve_insight(
    insight_id: str,
    payload: ApprovalNote,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> InsightRead:
    await db.insights.update_one(
        {"_id": parse_object_id(insight_id)},
        {
            "$set": {
                "approval.status": "approved",
                "approval.reviewedBy": str(user.get("_id", "")),
                "approval.reviewedAt": utc_now(),
                "approval.note": payload.note,
                "execution.status": "pending",
            }
        },
    )
    doc = await get_doc_or_404(db.insights, insight_id)
    return InsightRead.model_validate(doc)


@router.post("/{insight_id}/reject", response_model=InsightRead)
async def reject_insight(
    insight_id: str,
    payload: ApprovalNote,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> InsightRead:
    await db.insights.update_one(
        {"_id": parse_object_id(insight_id)},
        {
            "$set": {
                "approval.status": "rejected",
                "approval.reviewedBy": str(user.get("_id", "")),
                "approval.reviewedAt": utc_now(),
                "approval.note": payload.note,
                "execution.status": "none",
            }
        },
    )
    doc = await get_doc_or_404(db.insights, insight_id)
    return InsightRead.model_validate(doc)


@router.post("/{insight_id}/execute")
async def execute_insight(
    insight_id: str,
    payload: ConfirmAction,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from app.services.ad_actions import execute_insight_action
    from app.services.audit import log_audit

    doc = await get_doc_or_404(db.insights, insight_id)
    result = await execute_insight_action(db, doc, confirm=payload.confirm)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="insights",
        resource_id=insight_id,
        meta={"op": "execute"},
    )
    return result
