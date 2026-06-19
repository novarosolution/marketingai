from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse
from app.models.content import ContentCreate, ContentRead, ContentUpdate
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/content", tags=["content"])


@router.get("", response_model=PaginatedResponse[ContentRead])
async def list_content(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    week_of: date | None = Query(None, alias="weekOf"),
    platform: Literal["ig", "fb", "wa", "google"] | None = None,
    status_filter: Literal["idea", "scheduled", "posted"] | None = Query(
        None, alias="status"
    ),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[ContentRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    if week_of:
        query["weekOf"] = week_of.isoformat()
    if platform:
        query["platform"] = platform
    if status_filter:
        query["status"] = status_filter

    docs, total = await paginate(
        db.content, query, page, page_size, sort=[("weekOf", -1), ("day", 1)]
    )
    return build_paginated_response(docs, total, page, page_size, ContentRead)


@router.post("", response_model=ContentRead, status_code=status.HTTP_201_CREATED)
async def create_content(
    payload: ContentCreate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContentRead:
    doc = model_to_doc(payload)
    result = await db.content.insert_one(doc)
    created = await get_doc_or_404(db.content, str(result.inserted_id))
    return ContentRead.model_validate(created)


@router.get("/{content_id}", response_model=ContentRead)
async def get_content_item(
    content_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContentRead:
    doc = await get_doc_or_404(db.content, content_id)
    return ContentRead.model_validate(doc)


@router.patch("/{content_id}", response_model=ContentRead)
async def update_content(
    content_id: str,
    payload: ContentUpdate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContentRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        doc = await get_doc_or_404(db.content, content_id)
        return ContentRead.model_validate(doc)

    await db.content.update_one(
        {"_id": parse_object_id(content_id)},
        {"$set": updates},
    )
    doc = await get_doc_or_404(db.content, content_id)

    if updates.get("status") == "scheduled":
        from app.services.flow_orchestrator import emit_flow_event

        await emit_flow_event(
            db,
            event_type="content.scheduled",
            client_id=str(doc["clientId"]),
            payload={"contentId": content_id},
        )

    return ContentRead.model_validate(doc)


@router.delete("/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_content(
    content_id: str,
    _user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    result = await db.content.delete_one({"_id": parse_object_id(content_id)})
    if result.deleted_count == 0:
        await get_doc_or_404(db.content, content_id)
