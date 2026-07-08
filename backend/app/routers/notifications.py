"""In-app notifications center."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.common import PaginatedResponse, utc_now
from app.models.notification import NotificationMarkRead, NotificationRead
from app.utils.crud import build_paginated_response, paginate, parse_object_id, serialize_doc

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _parse_since(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


@router.get("", response_model=PaginatedResponse[NotificationRead])
async def list_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100, alias="pageSize"),
    unread_only: bool = Query(False, alias="unreadOnly"),
    ntype: str | None = Query(None, alias="type"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PaginatedResponse[NotificationRead]:
    query: dict = {"userId": user["_id"]}
    if unread_only:
        query["read"] = False
    if ntype:
        if ntype == "deal_at_risk":
            query["type"] = {"$in": ["deal_at_risk", "deal_risk"]}
        elif ntype == "reminder":
            query["type"] = {"$in": ["reminder", "task_due", "appointment"]}
        elif ntype == "system":
            query["type"] = {
                "$in": ["system", "daily_briefing", "activity", "mention", "comment", "task_assigned"]
            }
        else:
            query["type"] = ntype
    docs, total = await paginate(
        db.notifications, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, NotificationRead)


@router.get("/unread-count")
async def unread_count(
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    count = await db.notifications.count_documents({"userId": user["_id"], "read": False})
    return {"count": count}


@router.get("/sync")
async def sync_notifications(
    since: str | None = Query(None),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """Poll for new notifications — used for near-real-time UI updates."""
    since_dt = _parse_since(since)
    unread_count = await db.notifications.count_documents(
        {"userId": user["_id"], "read": False}
    )
    new_query: dict = {"userId": user["_id"]}
    if since_dt:
        new_query["createdAt"] = {"$gt": since_dt}
    cursor = db.notifications.find(new_query).sort("createdAt", -1).limit(25)
    new_docs = await cursor.to_list(25)
    items = [NotificationRead.model_validate(serialize_doc(d)) for d in new_docs]
    return {
        "unreadCount": unread_count,
        "newItems": items,
        "serverTime": utc_now().isoformat(),
    }


@router.post("/mark-read")
async def mark_read(
    payload: NotificationMarkRead,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    if payload.ids:
        ids = [parse_object_id(i) for i in payload.ids]
        await db.notifications.update_many(
            {"_id": {"$in": ids}, "userId": user["_id"]},
            {"$set": {"read": True}},
        )
    else:
        await db.notifications.update_many(
            {"userId": user["_id"], "read": False},
            {"$set": {"read": True}},
        )
    return {"ok": True}


@router.post("/{notification_id}/read")
async def mark_one_read(
    notification_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    await db.notifications.update_one(
        {"_id": parse_object_id(notification_id), "userId": user["_id"]},
        {"$set": {"read": True}},
    )
    return {"ok": True}
