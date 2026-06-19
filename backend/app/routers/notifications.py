"""In-app notifications center."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.common import PaginatedResponse
from app.models.notification import NotificationMarkRead, NotificationRead
from app.utils.crud import build_paginated_response, paginate, parse_object_id

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=PaginatedResponse[NotificationRead])
async def list_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100, alias="pageSize"),
    unread_only: bool = Query(False, alias="unreadOnly"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PaginatedResponse[NotificationRead]:
    query: dict = {"userId": user["_id"]}
    if unread_only:
        query["read"] = False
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
