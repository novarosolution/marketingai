"""Conversation history for AI Strategist chat."""

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.common import PaginatedResponse
from app.models.conversation import ConversationRead
from app.utils.crud import build_paginated_response, get_doc_or_404, paginate

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=PaginatedResponse[ConversationRead])
async def list_conversations(
    _user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50, alias="pageSize"),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query = {"userId": _user["_id"]}
    docs, total = await paginate(
        db.conversations, query, page, page_size, sort=[("updatedAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, ConversationRead)


@router.get("/{conversation_id}", response_model=ConversationRead)
async def get_conversation(
    conversation_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    doc = await get_doc_or_404(db.conversations, conversation_id)
    if str(doc.get("userId")) != str(_user["_id"]):
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="Not your conversation")
    return ConversationRead.model_validate(doc)
