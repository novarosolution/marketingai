"""Conversation history for AI Strategist chat."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.common import PaginatedResponse, utc_now
from app.models.conversation import ConversationPatch, ConversationRead
from app.services.audit import log_audit
from app.utils.crud import build_paginated_response, get_doc_or_404, paginate

router = APIRouter(prefix="/conversations", tags=["conversations"])


def _assert_owner(doc: dict, user: dict) -> None:
    if str(doc.get("userId")) != str(user["_id"]):
        raise HTTPException(status_code=403, detail="Not your conversation")


@router.get("", response_model=PaginatedResponse[ConversationRead])
async def list_conversations(
    _user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=50, alias="pageSize"),
    search: str | None = Query(None),
    kind: str | None = Query("strategist"),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query: dict = {"userId": _user["_id"]}
    if kind:
        query["kind"] = kind
    if search and search.strip():
        query["title"] = {"$regex": search.strip(), "$options": "i"}

    docs, total = await paginate(
        db.conversations,
        query,
        page,
        page_size,
        sort=[("pinned", -1), ("updatedAt", -1)],
    )
    return build_paginated_response(docs, total, page, page_size, ConversationRead)


@router.get("/{conversation_id}", response_model=ConversationRead)
async def get_conversation(
    conversation_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    doc = await get_doc_or_404(db.conversations, conversation_id)
    _assert_owner(doc, _user)
    return ConversationRead.model_validate(doc)


@router.patch("/{conversation_id}", response_model=ConversationRead)
async def patch_conversation(
    conversation_id: str,
    payload: ConversationPatch,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    doc = await get_doc_or_404(db.conversations, conversation_id)
    _assert_owner(doc, user)
    updates: dict = {"updatedAt": utc_now()}
    if payload.title is not None:
        updates["title"] = payload.title.strip()[:120]
    if payload.pinned is not None:
        updates["pinned"] = payload.pinned
    await db.conversations.update_one({"_id": doc["_id"]}, {"$set": updates})
    updated = await get_doc_or_404(db.conversations, conversation_id)
    return ConversationRead.model_validate(updated)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    doc = await get_doc_or_404(db.conversations, conversation_id)
    _assert_owner(doc, user)
    await db.conversations.delete_one({"_id": doc["_id"]})
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="conversation",
        resource_id=conversation_id,
    )
