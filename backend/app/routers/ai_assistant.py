"""Operations assistant command bar and daily briefings."""

from __future__ import annotations

import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.ai_assistant import (
    AssistantCommandRequest,
    AssistantCommandResponse,
    BriefingGenerateRequest,
    BriefingRead,
)
from app.models.common import utc_now
from app.models.conversation import Message
from app.services.ai_agent import proposals_from_context, run_operations_agent
from app.services.ai_briefing import generate_daily_briefing
from app.services.ai_data_query import _looks_like_data_query, answer_data_query
from app.services.ai_service import AIServiceError, claude_invoke_available
from app.utils.crud import get_doc_or_404, parse_object_id

router = APIRouter(prefix="/ai/assistant", tags=["ai-assistant"])

logger = logging.getLogger(__name__)


def _ai_http_error(exc: AIServiceError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


@router.post("/command", response_model=AssistantCommandResponse)
async def assistant_command(
    payload: AssistantCommandRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AssistantCommandResponse:
    """Global AI command bar — answers questions and drafts actions via tool-use."""
    now = utc_now()
    user_oid = user["_id"]

    if payload.conversation_id:
        conv = await get_doc_or_404(db.conversations, payload.conversation_id)
    else:
        title = payload.message[:60] + ("…" if len(payload.message) > 60 else "")
        insert = await db.conversations.insert_one(
            {
                "userId": user_oid,
                "title": title,
                "messages": [],
                "kind": "assistant",
                "createdAt": now,
                "updatedAt": now,
            }
        )
        conv = await get_doc_or_404(db.conversations, str(insert.inserted_id))

    claude_messages = [
        {"role": m["role"], "content": m["content"]}
        for m in conv.get("messages", [])
        if m.get("role") in ("user", "assistant")
    ]
    claude_messages.append({"role": "user", "content": payload.message})

    user_msg = Message(role="user", content=payload.message, ts=now)
    history = conv.get("messages", [])
    history.append(user_msg.model_dump(by_alias=True, mode="json"))
    await db.conversations.update_one(
        {"_id": conv["_id"]},
        {"$set": {"messages": history, "updatedAt": utc_now()}},
    )

    tools_used: list[str] = []
    reply_text: str
    ctx = None

    try:
        if payload.client_id and _looks_like_data_query(payload.message):
            reply_text, _trace = await answer_data_query(
                db,
                client_id=payload.client_id,
                question=payload.message,
                team_id=user["teamId"],
                user_id=user.get("_id"),
            )
            tools_used = ["data_query"]
        elif claude_invoke_available():
            result, ctx = await run_operations_agent(
                db,
                user=user,
                messages=claude_messages,
                default_client_id=payload.client_id,
            )
            reply_text = result.reply
            tools_used = result.tools_used
        else:
            raise AIServiceError("Claude is not configured for tool use.", status_code=503)
    except AIServiceError as exc:
        reply_text = (
            "I couldn't reach the AI provider right now. Your message is saved — "
            "please try again in a moment."
        )
        logger.warning("Assistant command failed: %s", exc)

    assistant_msg = Message(
        role="assistant", content=reply_text, ts=utc_now(), tools_used=tools_used
    )
    history.append(assistant_msg.model_dump(by_alias=True, mode="json"))
    await db.conversations.update_one(
        {"_id": conv["_id"]},
        {"$set": {"messages": history, "updatedAt": utc_now()}},
    )

    proposed = await proposals_from_context(db, ctx) if ctx else []

    return AssistantCommandResponse(
        conversationId=str(conv["_id"]),
        reply=reply_text,
        proposedActions=proposed,
        toolsUsed=tools_used,
    )


@router.post("/briefing/generate", response_model=BriefingRead)
async def generate_briefing(
    payload: BriefingGenerateRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BriefingRead:
    try:
        doc = await generate_daily_briefing(
            db,
            client_id=payload.client_id,
            user=user,
            force=payload.force,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc
    return BriefingRead.model_validate(doc)


@router.get("/briefing/latest", response_model=BriefingRead | None)
async def latest_briefing(
    client_id: str = Query(..., alias="clientId"),
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BriefingRead | None:
    today = date.today().isoformat()
    doc = await db.briefings.find_one(
        {
            "clientId": parse_object_id(client_id, "clientId"),
            "briefingDate": today,
        },
        sort=[("createdAt", -1)],
    )
    if doc is None:
        return None
    return BriefingRead.model_validate(doc)
