"""CRM activities API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.activity import ActivityCreate, ActivityRead, ActivityUpdate
from app.models.common import PaginatedResponse, utc_now
from app.services.audit import log_audit
from app.services.lead_scoring import ACTIVITY_SCORING_MAP, apply_score_event
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/activities", tags=["activities"])


@router.get("", response_model=PaginatedResponse[ActivityRead])
async def list_activities(
    contact_id: str = Query(..., alias="contactId"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100, alias="pageSize"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[ActivityRead]:
    query = {"contactId": parse_object_id(contact_id, "contactId")}
    docs, total = await paginate(
        db.activities, query, page, page_size, sort=[("at", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, ActivityRead)


@router.post("", response_model=ActivityRead, status_code=status.HTTP_201_CREATED)
async def create_activity(
    payload: ActivityCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ActivityRead:
    contact = await get_doc_or_404(db.contacts, payload.contact_id)
    doc = model_to_doc(payload)
    if not doc.get("at"):
        doc["at"] = utc_now()
    if not doc.get("by"):
        doc["by"] = user.get("name", "Unknown")
    result = await db.activities.insert_one(doc)
    aid = str(result.inserted_id)

    await db.contacts.update_one(
        {"_id": parse_object_id(payload.contact_id)},
        {"$set": {"lastActivityAt": doc["at"]}},
    )

    scoring_event = payload.scoring_event or ACTIVITY_SCORING_MAP.get(payload.type)
    if payload.type == "whatsapp" and "repl" in payload.body.lower():
        scoring_event = "reply"
    if scoring_event:
        await apply_score_event(
            db,
            contact_id=payload.contact_id,
            event_type=scoring_event,
            client_id=str(contact.get("clientId", "")),
        )

    await log_audit(
        db,
        user=user,
        action="create",
        resource="activities",
        resource_id=aid,
        client_id=str(contact.get("clientId", "")),
        meta={"contactId": payload.contact_id, "type": payload.type},
    )
    created = await get_doc_or_404(db.activities, aid)
    return ActivityRead.model_validate(created)


@router.patch("/{activity_id}", response_model=ActivityRead)
async def update_activity(
    activity_id: str,
    payload: ActivityUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ActivityRead:
    existing = await get_doc_or_404(db.activities, activity_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        return ActivityRead.model_validate(existing)
    await db.activities.update_one(
        {"_id": parse_object_id(activity_id)}, {"$set": updates}
    )
    contact = await db.contacts.find_one({"_id": existing["contactId"]})
    await log_audit(
        db,
        user=user,
        action="update",
        resource="activities",
        resource_id=activity_id,
        client_id=str(contact.get("clientId", "")) if contact else None,
    )
    doc = await get_doc_or_404(db.activities, activity_id)
    return ActivityRead.model_validate(doc)


@router.delete("/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_activity(
    activity_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.activities, activity_id)
    result = await db.activities.delete_one({"_id": parse_object_id(activity_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Activity not found")
    contact = await db.contacts.find_one({"_id": existing["contactId"]})
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="activities",
        resource_id=activity_id,
        client_id=str(contact.get("clientId", "")) if contact else None,
    )
