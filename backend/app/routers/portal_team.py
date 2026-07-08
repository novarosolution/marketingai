"""Agency-side portal message replies."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.common import utc_now
from app.models.portal import PortalMessageCreate, PortalMessageRead
from app.utils.crud import get_doc_or_404, parse_object_id, serialize_doc

router = APIRouter(prefix="/portal-team", tags=["portal-team"])


@router.get("/messages", response_model=list[PortalMessageRead])
async def list_portal_messages(
    client_id: str = Query(..., alias="clientId"),
    limit: int = Query(100, ge=1, le=200),
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[PortalMessageRead]:
    await get_doc_or_404(db.clients, client_id)
    docs = (
        await db.portal_messages.find({"clientId": parse_object_id(client_id)})
        .sort("createdAt", 1)
        .limit(limit)
        .to_list(limit)
    )
    return [PortalMessageRead.model_validate(serialize_doc(d)) for d in docs]


@router.post("/messages", response_model=PortalMessageRead, status_code=status.HTTP_201_CREATED)
async def reply_portal_message(
    payload: PortalMessageCreate,
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PortalMessageRead:
    await get_doc_or_404(db.clients, client_id)
    doc = {
        "clientId": parse_object_id(client_id),
        "senderType": "agency",
        "senderName": user.get("name", "Agency"),
        "senderId": user["_id"],
        "body": payload.body.strip(),
        "createdAt": utc_now(),
    }
    result = await db.portal_messages.insert_one(doc)
    created = await get_doc_or_404(db.portal_messages, str(result.inserted_id))
    return PortalMessageRead.model_validate(serialize_doc(created))
