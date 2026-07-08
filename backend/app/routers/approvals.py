"""Approval requests with notifications."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.approval_request import (
    ApprovalAction,
    ApprovalRequestCreate,
    ApprovalRequestRead,
)
from app.models.common import PaginatedResponse, utc_now
from app.services.notification_service import notify_user
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/approvals", tags=["approvals"])


async def _user_name(db: AsyncIOMotorDatabase, user_id: str) -> str:
    if not user_id:
        return ""
    u = await db.users.find_one({"_id": parse_object_id(user_id)})
    return u.get("name", "") if u else ""


@router.get("", response_model=PaginatedResponse[ApprovalRequestRead])
async def list_approvals(
    client_id: str = Query(..., alias="clientId"),
    status_filter: str | None = Query(None, alias="status"),
    assignee_id: str | None = Query(None, alias="assigneeId"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100, alias="pageSize"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[ApprovalRequestRead]:
    query: dict = {"clientId": parse_object_id(client_id)}
    if status_filter:
        query["status"] = status_filter
    if assignee_id:
        query["assigneeId"] = assignee_id
    docs, total = await paginate(
        db.approval_requests, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, ApprovalRequestRead)


@router.post("", response_model=ApprovalRequestRead, status_code=status.HTTP_201_CREATED)
async def create_approval(
    payload: ApprovalRequestCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ApprovalRequestRead:
    doc = model_to_doc(payload)
    doc["requestedBy"] = str(user["_id"])
    doc["requestedByName"] = user.get("name", "")
    doc["assigneeName"] = await _user_name(db, payload.assignee_id)
    doc["status"] = "pending"
    doc["reviewNote"] = ""
    doc["createdAt"] = utc_now()
    result = await db.approval_requests.insert_one(doc)
    aid = str(result.inserted_id)

    if payload.assignee_id:
        await notify_user(
            db,
            user_id=payload.assignee_id,
            ntype="approval",
            title=f"Approval needed: {payload.resource_label or payload.resource_type}",
            body=payload.note or "Please review and approve or reject.",
            link=f"{settings.frontend_origin.rstrip('/')}/approvals",
            client_id=payload.client_id,
        )

    return ApprovalRequestRead.model_validate(await get_doc_or_404(db.approval_requests, aid))


@router.post("/{approval_id}/approve", response_model=ApprovalRequestRead)
async def approve_request(
    approval_id: str,
    payload: ApprovalAction,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ApprovalRequestRead:
    existing = await get_doc_or_404(db.approval_requests, approval_id)
    now = utc_now()
    await db.approval_requests.update_one(
        {"_id": parse_object_id(approval_id)},
        {
            "$set": {
                "status": "approved",
                "reviewNote": payload.note,
                "reviewedAt": now,
            }
        },
    )
    doc = await get_doc_or_404(db.approval_requests, approval_id)
    requester = existing.get("requestedBy", "")
    if requester:
        await notify_user(
            db,
            user_id=str(requester),
            ntype="approval",
            title=f"Approved: {existing.get('resourceLabel', '')}",
            body=payload.note or "Your request was approved.",
            client_id=str(existing.get("clientId", "")),
        )
    return ApprovalRequestRead.model_validate(doc)


@router.post("/{approval_id}/reject", response_model=ApprovalRequestRead)
async def reject_request(
    approval_id: str,
    payload: ApprovalAction,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ApprovalRequestRead:
    existing = await get_doc_or_404(db.approval_requests, approval_id)
    now = utc_now()
    await db.approval_requests.update_one(
        {"_id": parse_object_id(approval_id)},
        {
            "$set": {
                "status": "rejected",
                "reviewNote": payload.note,
                "reviewedAt": now,
            }
        },
    )
    doc = await get_doc_or_404(db.approval_requests, approval_id)
    requester = existing.get("requestedBy", "")
    if requester:
        await notify_user(
            db,
            user_id=str(requester),
            ntype="approval",
            title=f"Rejected: {existing.get('resourceLabel', '')}",
            body=payload.note or "Your request was rejected.",
            client_id=str(existing.get("clientId", "")),
        )
    return ApprovalRequestRead.model_validate(doc)
