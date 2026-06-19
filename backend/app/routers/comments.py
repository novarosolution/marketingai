"""Comments on any record with @mentions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import utc_now
from app.models.record_comment import RecordCommentCreate, RecordCommentRead
from app.services.notification_service import notify_mentions
from app.utils.crud import get_doc_or_404, model_to_doc, parse_object_id, serialize_doc

router = APIRouter(prefix="/comments", tags=["comments"])


@router.get("", response_model=list[RecordCommentRead])
async def list_comments(
    client_id: str = Query(..., alias="clientId"),
    resource_type: str = Query(..., alias="resourceType"),
    resource_id: str = Query(..., alias="resourceId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[RecordCommentRead]:
    docs = (
        await db.record_comments.find(
            {
                "clientId": parse_object_id(client_id),
                "resourceType": resource_type,
                "resourceId": resource_id,
            }
        )
        .sort("createdAt", 1)
        .to_list(200)
    )
    return [RecordCommentRead.model_validate(serialize_doc(d)) for d in docs]


@router.post("", response_model=RecordCommentRead, status_code=status.HTTP_201_CREATED)
async def create_comment(
    payload: RecordCommentCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RecordCommentRead:
    doc = model_to_doc(payload)
    doc["authorId"] = str(user["_id"])
    doc["authorName"] = user.get("name", "")
    doc["createdAt"] = utc_now()

    link = f"{settings.frontend_origin.rstrip('/')}/{payload.resource_type.replace('_', '-')}"
    mention_ids = await notify_mentions(
        db,
        text=payload.body,
        team_id=user["teamId"],
        author_name=user.get("name", ""),
        client_id=payload.client_id,
        link=link,
        context="comment",
    )
    doc["mentions"] = mention_ids

    result = await db.record_comments.insert_one(doc)
    created = await get_doc_or_404(db.record_comments, str(result.inserted_id))
    return RecordCommentRead.model_validate(serialize_doc(created))
