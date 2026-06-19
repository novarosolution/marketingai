"""Operations assistant command bar and daily briefings."""

from __future__ import annotations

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
    ProposedActionSummary,
)
from app.models.common import utc_now
from app.models.conversation import Message
from app.services.ai_briefing import generate_daily_briefing
from app.services.ai_service import AIServiceError, run_agent_with_tools
from app.services.ai_tools import ToolContext, execute_tool, get_tool_definitions
from app.utils.crud import get_doc_or_404, parse_object_id

router = APIRouter(prefix="/ai/assistant", tags=["ai-assistant"])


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

    ctx = ToolContext(
        db=db,
        user=user,
        default_client_id=payload.client_id,
    )

    async def handler(name: str, tool_input: dict) -> str:
        return await execute_tool(name, tool_input, ctx)

    claude_messages = [
        {"role": m["role"], "content": m["content"]}
        for m in conv.get("messages", [])
        if m.get("role") in ("user", "assistant")
    ]
    claude_messages.append({"role": "user", "content": payload.message})

    try:
        result = await run_agent_with_tools(
            claude_messages,
            get_tool_definitions(),
            handler,
            max_tokens=4096,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    user_msg = Message(role="user", content=payload.message, ts=now)
    assistant_msg = Message(role="assistant", content=result.reply, ts=utc_now())
    history = conv.get("messages", [])
    history.extend(
        [
            user_msg.model_dump(by_alias=True, mode="json"),
            assistant_msg.model_dump(by_alias=True, mode="json"),
        ]
    )
    await db.conversations.update_one(
        {"_id": conv["_id"]},
        {"$set": {"messages": history, "updatedAt": utc_now()}},
    )

    proposed: list[ProposedActionSummary] = []
    for pid in ctx.proposal_ids:
        doc = await db.ai_proposals.find_one({"_id": parse_object_id(pid, "_id")})
        if doc:
            action = doc.get("action", {})
            proposed.append(
                ProposedActionSummary(
                    _id=pid,
                    kind=action.get("kind", ""),
                    label=action.get("label", ""),
                    risk=action.get("risk", "draft"),
                    status="pending",
                )
            )

    return AssistantCommandResponse(
        conversationId=str(conv["_id"]),
        reply=result.reply,
        proposedActions=proposed,
        toolsUsed=result.tools_used,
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
