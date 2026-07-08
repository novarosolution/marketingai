"""Audience segments API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.segment import (
    SegmentCreate,
    SegmentPreview,
    SegmentRead,
    SegmentUpdate,
)
from app.services.audit import log_audit
from app.services.segments import count_segment, evaluate_segment_contacts
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/segments", tags=["segments"])


@router.get("", response_model=PaginatedResponse[SegmentRead])
async def list_segments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[SegmentRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    docs, total = await paginate(
        db.segments, query, page, page_size, sort=[("name", 1)]
    )
    return build_paginated_response(docs, total, page, page_size, SegmentRead)


@router.post("", response_model=SegmentRead, status_code=status.HTTP_201_CREATED)
async def create_segment(
    payload: SegmentCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SegmentRead:
    doc = model_to_doc(payload)
    doc["createdAt"] = utc_now()
    result = await db.segments.insert_one(doc)
    sid = str(result.inserted_id)
    await log_audit(
        db, user=user, action="create", resource="segments",
        resource_id=sid, client_id=payload.client_id,
    )
    return SegmentRead.model_validate(await get_doc_or_404(db.segments, sid))


@router.get("/{segment_id}", response_model=SegmentRead)
async def get_segment(
    segment_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SegmentRead:
    return SegmentRead.model_validate(await get_doc_or_404(db.segments, segment_id))


@router.get("/{segment_id}/preview", response_model=SegmentPreview)
async def preview_segment(
    segment_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SegmentPreview:
    doc = await get_doc_or_404(db.segments, segment_id)
    contacts = await evaluate_segment_contacts(
        db,
        client_id=str(doc["clientId"]),
        rules=doc.get("rules") or [],
        limit=100,
    )
    total = await count_segment(
        db, client_id=str(doc["clientId"]), rules=doc.get("rules") or []
    )
    return SegmentPreview(
        segmentId=segment_id,
        count=total,
        sampleEmails=[c.get("email", "") for c in contacts[:5] if c.get("email")],
    )


@router.patch("/{segment_id}", response_model=SegmentRead)
async def update_segment(
    segment_id: str,
    payload: SegmentUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SegmentRead:
    existing = await get_doc_or_404(db.segments, segment_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if updates:
        await db.segments.update_one(
            {"_id": parse_object_id(segment_id)}, {"$set": updates}
        )
        await log_audit(
            db, user=user, action="update", resource="segments",
            resource_id=segment_id, client_id=str(existing.get("clientId", "")),
        )
    return SegmentRead.model_validate(await get_doc_or_404(db.segments, segment_id))


@router.delete("/{segment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_segment(
    segment_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.segments, segment_id)
    await db.segments.delete_one({"_id": parse_object_id(segment_id)})
    await log_audit(
        db, user=user, action="delete", resource="segments",
        resource_id=segment_id, client_id=str(existing.get("clientId", "")),
    )
