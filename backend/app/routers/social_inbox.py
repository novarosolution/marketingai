"""Unified social inbox — comments and DMs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.social_inbox import SocialInteractionRead, SocialReplyCreate
from app.services.audit import log_audit
from app.services.integrations import meta_social
from app.services.social_publish import sync_inbox_for_client
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    paginate,
    parse_object_id,
    serialize_doc,
)

router = APIRouter(prefix="/social/inbox", tags=["social-inbox"])


async def _enrich(doc: dict, db: AsyncIOMotorDatabase) -> SocialInteractionRead:
    s = serialize_doc(doc)
    acc = await db.social_accounts.find_one(
        {"_id": parse_object_id(str(s.get("accountId", "")))},
        {"displayName": 1},
    )
    return SocialInteractionRead.model_validate(
        {**s, "accountName": acc.get("displayName") if acc else None}
    )


@router.post("/sync")
async def sync_inbox(
    client_id: str = Query(..., alias="clientId"),
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, int]:
    count = await sync_inbox_for_client(db, client_id)
    return {"imported": count}


@router.get("", response_model=PaginatedResponse[SocialInteractionRead])
async def list_interactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    platform: str | None = None,
    type_filter: str | None = Query(None, alias="type"),
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[SocialInteractionRead]:
    query: dict = {"clientId": parse_object_id(client_id, "clientId"), "direction": "inbound"}
    if platform:
        query["platform"] = platform
    if type_filter:
        query["type"] = type_filter
    if status_filter:
        query["status"] = status_filter
    docs, total = await paginate(
        db.social_interactions, query, page, page_size, sort=[("createdAt", -1)]
    )
    items = [await _enrich(d, db) for d in docs]
    pages = (total + page_size - 1) // page_size if page_size else 0
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.post("/{interaction_id}/read", response_model=SocialInteractionRead)
async def mark_read(
    interaction_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> SocialInteractionRead:
    await db.social_interactions.update_one(
        {"_id": parse_object_id(interaction_id)},
        {"$set": {"status": "read"}},
    )
    doc = await get_doc_or_404(db.social_interactions, interaction_id)
    return await _enrich(doc, db)


@router.post("/{interaction_id}/reply", response_model=SocialInteractionRead)
async def reply_to_interaction(
    interaction_id: str,
    payload: SocialReplyCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialInteractionRead:
    interaction = await get_doc_or_404(db.social_interactions, interaction_id)
    account = await db.social_accounts.find_one(
        {"_id": parse_object_id(str(interaction["accountId"]))}
    )
    if not account:
        raise HTTPException(status_code=400, detail="Account not found")

    ext_id = interaction.get("externalId", "")
    if ext_id and account.get("platform") in ("fb", "ig"):
        token = await meta_social._account_token(db, account)
        if token:
            import httpx

            async with httpx.AsyncClient(timeout=20) as client:
                await client.post(
                    f"https://graph.facebook.com/v21.0/{ext_id}/comments",
                    data={"message": payload.body, "access_token": token},
                )

    await db.social_interactions.update_one(
        {"_id": parse_object_id(interaction_id)},
        {"$set": {"status": "replied"}},
    )
    reply_doc = {
        "clientId": interaction["clientId"],
        "accountId": interaction["accountId"],
        "platform": interaction.get("platform", ""),
        "type": interaction.get("type", "comment"),
        "externalId": f"reply-{interaction_id}",
        "postId": interaction.get("postId"),
        "authorName": "Novaro",
        "body": payload.body,
        "direction": "outbound",
        "status": "read",
        "createdAt": utc_now(),
    }
    await db.social_interactions.insert_one(reply_doc)
    await log_audit(
        db,
        user=user,
        action="reply",
        resource="social_interactions",
        resource_id=interaction_id,
    )
    doc = await get_doc_or_404(db.social_interactions, interaction_id)
    return await _enrich(doc, db)
