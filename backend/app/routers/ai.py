"""AI-powered marketing endpoints powered by Claude."""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role

logger = logging.getLogger(__name__)
from app.models.ai import (
    AnalyzeAction,
    AnalyzeRequest,
    AnalyzeResponse,
    ContactSummarizeRequest,
    ContactSummarizeResponse,
    DealSummarizeRequest,
    DealSummarizeResponse,
    DealsAtRiskRequest,
    DealsAtRiskResponse,
    AtRiskDeal,
    FormCopyRequest,
    FormCopyResponse,
    LandingPageCopyRequest,
    LandingPageCopyResponse,
    FunnelDesignRequest,
    FunnelDesignResponse,
    FunnelDesignStep,
    EmailWriteRequest,
    EmailWriteResponse,
    SubjectLinesRequest,
    SubjectLinesResponse,
    DraftReplyRequest,
    DraftReplyResponse,
    WriteBroadcastRequest,
    WriteBroadcastResponse,
    WorkflowBuildRequest,
    WorkflowBuildResponse,
    SocialWeekPostsRequest,
    SocialWeekPostsResponse,
    SocialWeekPostItem,
    SocialReplyCommentRequest,
    SocialReplyCommentResponse,
    StudioGenerateRequest,
    StudioGenerateResponse,
    StudioImageGenerateRequest,
    StudioImageGenerateResponse,
    SuggestKeywordsRequest,
    SuggestKeywordsResponse,
    GbpPostWriteRequest,
    GbpPostWriteResponse,
    AdsOptimizeRequest,
    AdsOptimizeResponse,
    AdsOptimizeProposal,
    MonthlySummaryRequest,
    MonthlySummaryResponse,
    ReviewReplyDraftRequest,
    ReviewReplyDraftResponse,
    TranslateRequest,
    TranslateResponse,
    TranscribeResponse,
    DataQueryRequest,
    DataQueryResponse,
    AltTextRequest,
    AltTextResponse,
    TagSuggestRequest,
    TagSuggestResponse,
    SentimentRequest,
    SentimentResponse,
    IntentRequest,
    IntentResponse,
    ExtractRequest,
    ExtractResponse,
    LeadScoreRationaleRequest,
    LeadScoreRationaleResponse,
    CampaignBriefRequest,
    CampaignBriefResponse,
    ChatRequest,
    ChatResponse,
    ContentDayPlan,
    ContentWeekRequest,
    ContentWeekResponse,
    StrategyAdaptRequest,
    StrategyAIResponse,
    StrategyRequest,
)
from app.models.common import utc_now
from app.models.conversation import Message
from app.models.strategy import StrategyRead
from app.db import get_db
from app.services.ai_service import AIServiceError, SYS, async_call_claude, stream_claude
from app.services.ai_generator import extract_json, generate_json, generate_text
from app.services.ai_client_context import (
    ROLE_ADS,
    ROLE_COPY,
    ROLE_CRM,
    ROLE_EMAIL,
    ROLE_GBP,
    ROLE_SEO,
    ROLE_SOCIAL,
    ROLE_SOCIAL_COMMUNITY,
    ROLE_STUDIO,
    ROLE_STUDIO_ADS,
    ROLE_STUDIO_BLOG,
    ROLE_STUDIO_REPURPOSE,
    ClientAIPackage,
    build_client_system,
    client_aware_json,
    prepare_client_ai,
)
from app.services.context import get_client_context
from app.utils.crud import get_doc_or_404, parse_object_id

router = APIRouter(prefix="/ai", tags=["ai"])


def _ai_http_error(exc: AIServiceError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


async def _persist_conversation_messages(
    db: AsyncIOMotorDatabase,
    conv_id,
    messages: list,
) -> None:
    """Write conversation messages to MongoDB (never deletes — append/update only)."""
    await db.conversations.update_one(
        {"_id": parse_object_id(conv_id)},
        {"$set": {"messages": messages, "updatedAt": utc_now()}},
    )


async def _generate_chat_reply(
    claude_messages: list[dict[str, str]],
    *,
    system_prompt: str,
) -> str:
    """Stream-capable fallback chain: Bedrock → Claude → Groq/Gemini."""
    from app.config import settings as app_settings
    from app.services.ai_providers.bedrock import BedrockProvider
    from app.services.ai_providers.registry import generate_chat_text

    use_bedrock = (
        app_settings.bedrock_prefer_over_claude or not app_settings.anthropic_configured()
    ) and BedrockProvider().is_available()
    if use_bedrock:
        try:
            bedrock = BedrockProvider()
            parts: list[str] = []
            async for chunk in bedrock.stream_messages(
                claude_messages, system=system_prompt, max_tokens=1200
            ):
                parts.append(chunk)
            if parts:
                return "".join(parts)
        except AIServiceError as bedrock_exc:
            logger.warning("Bedrock chat failed: %s", bedrock_exc)

    from app.services.ai_service import claude_invoke_available

    if claude_invoke_available():
        try:
            parts = []
            async for chunk in stream_claude(claude_messages, system=system_prompt):
                parts.append(chunk)
            if parts:
                return "".join(parts)
        except AIServiceError as claude_exc:
            logger.warning("Claude chat failed, falling back to free providers: %s", claude_exc)

    chat_result = await generate_chat_text(
        claude_messages, system=system_prompt, max_tokens=1200
    )
    return chat_result.text


def _cascade_ctx(
    db: AsyncIOMotorDatabase,
    user: dict,
    client_id: str | None,
    feature: str,
) -> dict:
    """Kwargs for cascade-aware generate_text/json."""
    return {
        "db": db,
        "team_id": user.get("teamId"),
        "client_id": client_id,
        "user_id": user.get("_id"),
        "feature": feature,
    }


def _messages_for_claude(stored: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [
        {"role": msg["role"], "content": msg["content"]}
        for msg in stored
        if msg.get("role") in ("user", "assistant")
    ]


async def _handle_forget_memory(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    query: str,
    client_id: str | None,
) -> str:
    from app.services.memory.search import retrieve_memories
    from app.services.memory.store import delete_memory

    matches = await retrieve_memories(
        db,
        team_id=team_id,
        user_id=user_id,
        query=query,
        client_id=client_id,
        limit=5,
        min_score=0.35,
    )
    removed = 0
    for m in matches:
        if query.lower() in m.content.lower() or m.score >= 0.5:
            if await delete_memory(db, team_id=team_id, memory_id=m.memory_id):
                removed += 1
    if removed:
        return f"Done — I removed {removed} matching memor{'y' if removed == 1 else 'ies'}."
    return "I couldn't find a matching memory to forget. Try the Memory screen to browse and delete."


async def _prepare_chat_memory(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    message: str,
    client_id: str | None,
    system_prompt: str,
    conversation_id: str | None,
) -> tuple[str, list[dict], str | None, list]:
    """Handle remember/forget intents; enrich system with ranked retrieval context."""
    from app.models.memory import MemoryRecallItem
    from app.services.context_retrieval.assembler import assemble_chat_context
    from app.services.memory.capture import parse_forget_intent, parse_remember_intent, save_explicit_memory

    remember = parse_remember_intent(message)
    if remember:
        await save_explicit_memory(
            db,
            team_id=user["teamId"],
            user_id=user["_id"],
            content=remember,
            client_id=client_id,
            conversation_id=conversation_id,
        )
        recall = MemoryRecallItem(
            _id="explicit",
            content=remember[:300],
            scope="client" if client_id else "user",
            source="explicit",
            importance=0.9,
            pinned=False,
            clientId=client_id,
        )
        return (
            system_prompt,
            [recall.model_dump(by_alias=True, mode="json")],
            f"Got it — I'll remember: **{remember}**. I'll apply this in future conversations automatically.",
            [],
        )

    forget = parse_forget_intent(message)
    if forget:
        reply = await _handle_forget_memory(
            db,
            team_id=user["teamId"],
            user_id=user["_id"],
            query=forget,
            client_id=client_id,
        )
        return system_prompt, [], reply, []

    assembled = await assemble_chat_context(
        db,
        query=message,
        team_id=user["teamId"],
        user_id=user["_id"],
        client_id=client_id,
    )
    enriched = system_prompt
    if assembled.context_block:
        enriched = f"{system_prompt}\n\n{assembled.context_block}".strip()
    used = [r.model_dump(by_alias=True, mode="json") for r in assembled.memories_used]
    return enriched, used, None, assembled.retrieval_items


async def _capture_chat_memories(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    user_message: str,
    assistant_reply: str,
    client_id: str | None,
    conversation_id: str,
    skip: bool = False,
) -> None:
    if skip or not assistant_reply.strip():
        return
    from app.services.memory.capture import extract_and_store_memories

    try:
        await extract_and_store_memories(
            db,
            team_id=user["teamId"],
            user_id=user["_id"],
            user_message=user_message,
            assistant_reply=assistant_reply,
            client_id=client_id,
            conversation_id=conversation_id,
        )
    except Exception as exc:
        logger.debug("Post-chat memory capture skipped: %s", exc)


async def _load_attachment_context(
    db: AsyncIOMotorDatabase,
    attachment_ids: list[str],
) -> str:
    if not attachment_ids:
        return ""
    parts: list[str] = []
    for aid in attachment_ids[:5]:
        try:
            doc = await db.assets.find_one({"_id": parse_object_id(aid, "attachmentId")})
        except Exception:
            continue
        if not doc:
            continue
        name = doc.get("name", "attachment")
        if doc.get("visionDescription"):
            parts.append(f"[{name}] {doc['visionDescription'][:2000]}")
        elif doc.get("extractedText"):
            parts.append(f"[{name}]\n{doc['extractedText'][:3000]}")
        else:
            parts.append(f"[{name}] (uploaded file — type {doc.get('mimeType', 'unknown')})")
    if not parts:
        return ""
    return "ATTACHED FILES:\n" + "\n\n".join(parts)


async def _maybe_auto_title(
    db: AsyncIOMotorDatabase,
    conv_id,
    history: list[dict],
) -> None:
    """Generate a short title after first assistant reply."""
    if len(history) < 2:
        return
    assistant = next((m for m in reversed(history) if m.get("role") == "assistant"), None)
    user = next((m for m in history if m.get("role") == "user"), None)
    if not assistant or not user:
        return
    title = user.get("content", "")[:48].strip()
    if assistant.get("content"):
        snippet = assistant["content"].replace("\n", " ")[:40].strip()
        if snippet:
            title = f"{title} — {snippet}"[:72]
    await db.conversations.update_one(
        {"_id": parse_object_id(conv_id)},
        {"$set": {"title": title + ("…" if len(title) >= 70 else ""), "updatedAt": utc_now()}},
    )


async def _resolve_business_context(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str | None,
    business: Any | None,
) -> tuple[str, ObjectId | None]:
    if client_id:
        ctx = await get_client_context(db, client_id)
        return ctx, parse_object_id(client_id, "clientId")
    if business:
        lines = [
            f"Business: {business.name} ({business.type}, {business.industry})",
            f"Description: {business.description}",
            f"Target audience: {business.target_audience}",
        ]
        if business.budget_inr:
            lines.append(f"Budget: ₹{business.budget_inr:,.0f}")
        return "\n".join(lines), None
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Provide clientId or business details",
    )


async def _next_strategy_version(db: AsyncIOMotorDatabase, client_oid: ObjectId) -> int:
    latest = await db.strategies.find_one(
        {"clientId": client_oid},
        sort=[("version", -1)],
    )
    return (latest["version"] + 1) if latest else 1


async def _archive_active_strategies(db: AsyncIOMotorDatabase, client_oid: ObjectId) -> None:
    await db.strategies.update_many(
        {"clientId": client_oid, "status": "active"},
        {"$set": {"status": "archived"}},
    )


def _parse_channels_and_kpis(markdown: str) -> tuple[list[str], list[str]]:
    channels: list[str] = []
    kpis: list[str] = []
    lower = markdown.lower()
    channel_keywords = [
        "instagram",
        "facebook",
        "whatsapp",
        "google",
        "meta",
        "youtube",
        "gbp",
        "google business",
    ]
    kpi_keywords = ["roas", "cpl", "leads", "conversion", "reach", "ctr", "cpa"]
    for word in channel_keywords:
        if word in lower and word not in channels:
            channels.append(word)
    for word in kpi_keywords:
        if word in lower and word not in kpis:
            kpis.append(word)
    return channels[:6], kpis[:6]


async def _try_self_knowledge_answer(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    message: str,
    client_id: str | None,
) -> tuple[str, list[str], dict] | None:
    """Honest meta-answers from registry, Brain, and memory — no LLM hallucination."""
    from app.services.self_knowledge.answers import build_self_knowledge_answer, is_self_knowledge_query

    if not is_self_knowledge_query(message):
        return None
    result = await build_self_knowledge_answer(
        db, user=user, message=message, client_id=client_id
    )
    trace = {
        "mode": "self-knowledge",
        "finalProvider": "introspection",
        "finalModel": "registry+brain+memory",
        "externalCall": False,
        "feature": "chat",
        "queryKind": result["queryKind"],
        "sources": result.get("sources", {}),
    }
    return result["reply"], result["toolsUsed"], trace


async def _run_chat_agent_if_needed(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    message: str,
    client_id: str | None,
    history: list[dict],
    system_prompt: str | None = None,
) -> tuple[str | None, list[str], list[dict], dict | None]:
    """Return (reply, tools_used, proposed_actions, ai_trace) when agent tools apply."""
    from app.services.ai_agent import (
        needs_agent_tools,
        proposals_from_context,
        run_operations_agent,
    )
    from app.services.ai_client_context import prepare_client_ai
    from app.services.ai_persona import build_assistant_system
    from app.services.ai_service import agent_tools_available
    from app.services.ai_settings_service import get_team_ai_settings

    if not needs_agent_tools(message) or not agent_tools_available():
        return None, [], [], None

    claude_messages = _messages_for_claude(history)
    if system_prompt:
        system = system_prompt
    else:
        tone = (await get_team_ai_settings(db, user["teamId"])).ai_tone
        pkg = await prepare_client_ai(db, client_id) if client_id else None
        system = build_assistant_system(tone, pkg if pkg and pkg.client_id else None)

    result, ctx = await run_operations_agent(
        db,
        user=user,
        messages=claude_messages,
        default_client_id=client_id,
        system=system,
    )
    proposed = [
        p.model_dump(by_alias=True, mode="json")
        for p in await proposals_from_context(db, ctx)
    ]
    trace = {
        "mode": "agent-tools",
        "finalProvider": result.provider,
        "finalModel": "tool-use",
        "externalCall": True,
        "feature": "chat",
    }
    return result.reply, result.tools_used, proposed, trace


@router.get("/orchestrator/settings")
async def orchestrator_settings(
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """Orchestrator thresholds — recall vs escalate, auto-answer features."""
    from app.services.brain.admin import get_brain_settings

    s = await get_brain_settings(db, user["teamId"])
    return {
        "recallThreshold": s.get("confidenceThreshold"),
        "autoAnswerFeatures": s.get("autoAnswerFeatures"),
        "brainEnabled": s.get("brainEnabled"),
        "pipeline": ["recall", "understand", "gather", "compose", "verify", "learn"],
    }


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Chat with Novaro Strategist",
    description=(
        "Send a message to the AI strategist. Creates a new conversation when "
        "`conversationId` is omitted. Pass `clientId` to inject live metrics context. "
        "Set `stream: true` to receive Server-Sent Events (`text/event-stream`) with "
        "incremental text chunks and a final `{done: true, conversationId}` event."
    ),
)
async def chat(
    payload: ChatRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ChatResponse | StreamingResponse:
    from app.services.ai_usage import enforce_ai_limits, log_ai_call
    from app.services.ai_persona import build_assistant_system, build_chat_system
    from app.services.ai_settings_service import get_team_ai_settings

    user_oid = _user["_id"]
    now = utc_now()

    await enforce_ai_limits(db, _user["teamId"], payload.client_id)

    ai_settings = await get_team_ai_settings(db, _user["teamId"])
    ai_tone = ai_settings.ai_tone

    pkg = (
        await prepare_client_ai(
            db,
            payload.client_id,
            include_metrics=False,
            include_activity=False,
        )
        if payload.client_id
        else ClientAIPackage.empty()
    )
    system_prompt = build_chat_system(ai_tone, pkg)
    ctx_used = pkg.context_used if payload.client_id else None
    memories_used: list[dict] = []
    retrieval_items: list = []

    if payload.conversation_id:
        conv = await get_doc_or_404(db.conversations, payload.conversation_id)
    else:
        title = payload.message[:60] + ("…" if len(payload.message) > 60 else "")
        insert = await db.conversations.insert_one(
            {
                "userId": user_oid,
                "title": title,
                "kind": "personal" if payload.mode == "novaro-only" else "strategist",
                "clientId": payload.client_id,
                "pinned": False,
                "messages": [],
                "createdAt": now,
                "updatedAt": now,
            }
        )
        conv = await get_doc_or_404(db.conversations, str(insert.inserted_id))

    history = conv.get("messages", [])

    if payload.regenerate and history:
        while history and history[-1].get("role") == "assistant":
            history.pop()
        if history and history[-1].get("role") == "user":
            payload = payload.model_copy(update={"message": history[-1].get("content", payload.message)})
            history.pop()
    elif payload.edit_resend and payload.message_index is not None:
        idx = max(0, min(payload.message_index, len(history) - 1))
        history = history[:idx]

    attach_ctx = await _load_attachment_context(db, payload.attachment_ids)
    message_body = payload.message
    if attach_ctx:
        message_body = f"{payload.message}\n\n{attach_ctx}"

    user_message = Message(role="user", content=message_body, ts=now)
    if payload.attachment_ids:
        user_message = Message(
            role="user",
            content=message_body,
            ts=now,
            attachments=[{"assetId": a} for a in payload.attachment_ids],
        )
    history.append(user_message.model_dump(by_alias=True, mode="json"))

    # Save user message immediately — survives AI failures and restarts
    await _persist_conversation_messages(db, conv["_id"], history)

    conv_id_str = str(conv["_id"])
    system_prompt, memories_used, memory_short_circuit, retrieval_items = await _prepare_chat_memory(
        db,
        user=_user,
        message=payload.message,
        client_id=payload.client_id,
        system_prompt=system_prompt,
        conversation_id=conv_id_str,
    )
    from app.services.ai_output import output_guidance_for_message

    system_prompt = f"{system_prompt}\n\n{output_guidance_for_message(payload.message)}".strip()
    if retrieval_items:
        from app.services.context_retrieval.assembler import merge_into_context_used

        activity_lines = [
            f"{item.title}: {item.snippet[:100]}"
            for item in retrieval_items
            if item.kind == "activity"
        ]
        ctx_used = merge_into_context_used(
            ctx_used,
            retrieval_items=retrieval_items,
            recent_activity=activity_lines[:4] or None,
        )

    claude_messages = _messages_for_claude(history)
    ai_trace: dict | None = None

    if payload.stream:

        async def sse_generator():
            nonlocal ai_trace, ctx_used
            conv_id = conv_id_str
            yield f"data: {json.dumps({'conversationId': conv_id, 'saved': True})}\n\n"
            if memories_used:
                yield f"data: {json.dumps({'memoriesUsed': memories_used})}\n\n"

            full_reply = ""
            tools_used: list[str] = []
            proposed_actions: list[dict] = []
            try:
                if memory_short_circuit:
                    full_reply = memory_short_circuit
                    yield f"data: {json.dumps({'text': full_reply})}\n\n"
                elif payload.mode == "novaro-only":
                    from app.services.novaro_only_chat import (
                        run_novaro_only_chat,
                        stream_novaro_only_text,
                    )

                    if payload.opt_in_full_ai:
                        yield f"data: {json.dumps({'status': 'Researching with full AI (one-time opt-in)…'})}\n\n"
                        from app.services.reasoning.pipeline import run_simple_chat
                        from app.services.novaro_only_chat import store_research_to_brain

                        rr = await run_simple_chat(
                            db,
                            message=payload.message,
                            system=system_prompt,
                            team_id=_user["teamId"],
                            client_id=payload.client_id,
                            user_id=user_oid,
                            forced_provider=payload.forced_provider,
                        )
                        full_reply = rr.reply
                        ai_trace = rr.trace or {}
                        entry_id = await store_research_to_brain(
                            db,
                            team_id=_user["teamId"],
                            user_id=user_oid,
                            question=payload.message,
                            answer=full_reply,
                            client_id=payload.client_id,
                            source_provider=ai_trace.get("finalProvider", ""),
                            source_model=ai_trace.get("finalModel", ""),
                        )
                        ai_trace["researchOptIn"] = True
                        ai_trace["novaroOnly"] = False
                        ai_trace["brainStored"] = True
                        ai_trace["brainKnowledgeId"] = entry_id
                        ai_trace["recommendedLabel"] = "Researched with full AI · saved to Brain"
                        yield f"data: {json.dumps({'aiTrace': ai_trace})}\n\n"
                        yield f"data: {json.dumps({'text': full_reply})}\n\n"
                    else:
                        result = await run_novaro_only_chat(
                            db,
                            team_id=_user["teamId"],
                            user_id=user_oid,
                            message=payload.message,
                            client_id=payload.client_id,
                            feature="personal_chat",
                        )
                        ai_trace = result.trace
                        tools_used = result.tools_used
                        if result.retrieval_items:
                            from app.services.context_retrieval.assembler import merge_into_context_used

                            ctx_used = merge_into_context_used(
                                ctx_used,
                                retrieval_items=result.retrieval_items,
                            )
                        yield f"data: {json.dumps({'aiTrace': ai_trace, 'status': 'novaro-only'})}\n\n"
                        async for chunk in stream_novaro_only_text(result.reply):
                            full_reply += chunk
                            yield f"data: {json.dumps({'text': chunk})}\n\n"
                else:
                    from app.services.orchestrator import stream_orchestrator

                    async for event in stream_orchestrator(
                        db,
                        user=_user,
                        message=payload.message,
                        system=system_prompt,
                        client_id=payload.client_id,
                        history=history,
                        forced_provider=payload.forced_provider,
                        context_used=ctx_used,
                    ):
                        if "status" in event:
                            yield f"data: {json.dumps({'status': event['status']})}\n\n"
                        elif "aiTrace" in event:
                            ai_trace = event["aiTrace"]
                            yield f"data: {json.dumps({'aiTrace': ai_trace})}\n\n"
                        elif "text" in event:
                            full_reply += event["text"]
                            yield f"data: {json.dumps({'text': event['text']})}\n\n"
                        elif "result" in event:
                            r = event["result"]
                            ai_trace = r.trace
                            tools_used = r.tools_used
                            proposed_actions = r.proposed_actions
                            if r.retrieval_items:
                                from app.services.context_retrieval.assembler import merge_into_context_used

                                ctx_used = merge_into_context_used(
                                    ctx_used,
                                    retrieval_items=r.retrieval_items,
                                )
            except AIServiceError as exc:
                logger.warning("All chat providers failed: %s", exc)
                full_reply = (
                    "I couldn't reach the AI provider right now. Your message is saved — "
                    "please try again in a moment."
                )
                yield f"data: {json.dumps({'text': full_reply})}\n\n"

            from app.services.ai_output import polish_ai_output

            if full_reply and not memory_short_circuit:
                full_reply = polish_ai_output(full_reply)

            assistant_msg: dict = Message(role="assistant", content=full_reply, ts=utc_now()).model_dump(
                by_alias=True, mode="json"
            )
            if ai_trace:
                assistant_msg["aiTrace"] = ai_trace
            if tools_used:
                assistant_msg["toolsUsed"] = tools_used
            if proposed_actions:
                assistant_msg["proposedActions"] = proposed_actions
            if ctx_used:
                assistant_msg["contextUsed"] = ctx_used.model_dump(by_alias=True, mode="json")
            if memories_used:
                assistant_msg["memoriesUsed"] = memories_used
            history.append(assistant_msg)
            await _persist_conversation_messages(db, conv_id, history)
            await _maybe_auto_title(db, conv_id, history)
            await _capture_chat_memories(
                db,
                user=_user,
                user_message=payload.message,
                assistant_reply=full_reply,
                client_id=payload.client_id,
                conversation_id=conv_id,
                skip=bool(memory_short_circuit) or payload.mode == "novaro-only",
            )
            await log_ai_call(db, user=_user, client_id=payload.client_id, endpoint="chat")
            ctx_payload = ctx_used.model_dump(by_alias=True, mode="json") if ctx_used else None
            done_payload: dict = {
                "conversationId": conv_id,
                "done": True,
                "contextUsed": ctx_payload,
                "memoriesUsed": memories_used,
                "saved": True,
                "toolsUsed": tools_used,
                "proposedActions": proposed_actions,
            }
            if ai_trace:
                done_payload["aiTrace"] = ai_trace
            yield f"data: {json.dumps(done_payload)}\n\n"

        return StreamingResponse(sse_generator(), media_type="text/event-stream")

    reply = ""
    chat_result = None
    tools_used: list[str] = []
    proposed_actions: list[dict] = []
    try:
        if memory_short_circuit:
            reply = memory_short_circuit
        elif payload.mode == "novaro-only":
            from app.services.novaro_only_chat import run_novaro_only_chat

            if payload.opt_in_full_ai:
                from app.services.reasoning.pipeline import run_simple_chat
                from app.services.novaro_only_chat import store_research_to_brain

                rr = await run_simple_chat(
                    db,
                    message=payload.message,
                    system=system_prompt,
                    team_id=_user["teamId"],
                    client_id=payload.client_id,
                    user_id=user_oid,
                    forced_provider=payload.forced_provider,
                )
                reply = rr.reply
                ai_trace = rr.trace or {}
                entry_id = await store_research_to_brain(
                    db,
                    team_id=_user["teamId"],
                    user_id=user_oid,
                    question=payload.message,
                    answer=reply,
                    client_id=payload.client_id,
                    source_provider=ai_trace.get("finalProvider", ""),
                    source_model=ai_trace.get("finalModel", ""),
                )
                ai_trace["researchOptIn"] = True
                ai_trace["novaroOnly"] = False
                ai_trace["brainStored"] = True
                ai_trace["brainKnowledgeId"] = entry_id
            else:
                result = await run_novaro_only_chat(
                    db,
                    team_id=_user["teamId"],
                    user_id=user_oid,
                    message=payload.message,
                    client_id=payload.client_id,
                    feature="personal_chat",
                )
                reply = result.reply
                ai_trace = result.trace
                tools_used = result.tools_used
                if result.retrieval_items:
                    from app.services.context_retrieval.assembler import merge_into_context_used

                    ctx_used = merge_into_context_used(
                        ctx_used,
                        retrieval_items=result.retrieval_items,
                    )
        else:
            from app.services.orchestrator import run_orchestrator

            orch = await run_orchestrator(
                db,
                user=_user,
                message=payload.message,
                system=system_prompt,
                client_id=payload.client_id,
                history=history,
                forced_provider=payload.forced_provider,
                context_used=ctx_used,
            )
            reply = orch.reply
            ai_trace = orch.trace
            tools_used = orch.tools_used
            proposed_actions = orch.proposed_actions
            if orch.retrieval_items:
                from app.services.context_retrieval.assembler import merge_into_context_used

                ctx_used = merge_into_context_used(
                    ctx_used,
                    retrieval_items=orch.retrieval_items,
                )
            chat_result = type(
                "ChatResult",
                (),
                {
                    "provider": ai_trace.get("finalProvider"),
                    "model": ai_trace.get("finalModel"),
                    "input_tokens": 0,
                    "output_tokens": 0,
                },
            )()
    except AIServiceError as exc:
        reply = (
            "I couldn't reach the AI provider right now. Your message is saved — "
            "please try again in a moment."
        )
        logger.warning("Chat reply failed, saved user message only: %s", exc)

    from app.services.ai_output import polish_ai_output

    if reply and not memory_short_circuit:
        reply = polish_ai_output(reply)

    from app.services.ai_settings_service import log_model_call

    if chat_result:
        await log_model_call(
            db,
            team_id=_user.get("teamId"),
            client_id=payload.client_id,
            feature="chat",
            mode=ai_trace.get("mode", "claude-only") if ai_trace else "claude-only",
            provider=chat_result.provider,
            model=chat_result.model,
            input_tokens=chat_result.input_tokens,
            output_tokens=chat_result.output_tokens,
            stage="final",
            user_id=_user.get("_id"),
        )

    assistant_msg: dict = Message(role="assistant", content=reply, ts=utc_now()).model_dump(
        by_alias=True, mode="json"
    )
    if ai_trace:
        assistant_msg["aiTrace"] = ai_trace
    if tools_used:
        assistant_msg["toolsUsed"] = tools_used
    if memories_used:
        assistant_msg["memoriesUsed"] = memories_used
    history.append(assistant_msg)

    await _persist_conversation_messages(db, conv["_id"], history)
    await _capture_chat_memories(
        db,
        user=_user,
        user_message=payload.message,
        assistant_reply=reply,
        client_id=payload.client_id,
        conversation_id=conv_id_str,
        skip=bool(memory_short_circuit) or payload.mode == "novaro-only",
    )
    await log_ai_call(db, user=_user, client_id=payload.client_id, endpoint="chat")

    return ChatResponse(
        conversationId=conv["_id"],
        reply=reply,
        messages=[Message.model_validate(m) for m in history],
        contextUsed=ctx_used,
        memoriesUsed=memories_used,
        toolsUsed=tools_used,
        proposedActions=proposed_actions,
    )


@router.post(
    "/strategy",
    response_model=StrategyAIResponse,
    summary="Generate a 30-day marketing strategy",
)
async def generate_strategy(
    payload: StrategyRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StrategyAIResponse:
    context, client_oid = await _resolve_business_context(
        db,
        client_id=payload.client_id,
        business=payload.business_details,
    )

    prompt = (
        f"Create a complete 30-day marketing strategy for this business.\n\n"
        f"{context}\n\n"
        "Include: positioning statement, recommended channels with ₹ budgets, "
        "week-by-week content themes, paid vs organic mix, WhatsApp funnel steps, "
        "and measurable KPIs with targets. Use markdown with clear headings. "
        "End with a **Channels:** line and **KPIs:** line listing comma-separated values."
    )

    try:
        plan_markdown = await generate_text(
            prompt, max_tokens=2500, **_cascade_ctx(db, _user, payload.client_id, "strategy")
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    if client_oid is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="clientId is required to save a strategy",
        )

    channels, kpis = _parse_channels_and_kpis(plan_markdown)
    version = await _next_strategy_version(db, client_oid)
    await _archive_active_strategies(db, client_oid)
    user_oid = _user["_id"]

    goal_line = plan_markdown.split("\n")[0].strip("# ").strip() or "30-day growth plan"
    doc = {
        "clientId": client_oid,
        "version": version,
        "goal": goal_line[:200],
        "planMarkdown": plan_markdown,
        "channels": channels,
        "kpis": kpis,
        "status": "active",
        "createdBy": user_oid,
        "createdAt": utc_now(),
    }
    result = await db.strategies.insert_one(doc)
    saved = await get_doc_or_404(db.strategies, str(result.inserted_id))

    from app.services.flow_orchestrator import emit_flow_event

    await emit_flow_event(
        db,
        event_type="strategy.created",
        client_id=payload.client_id,
        payload={
            "strategyId": str(result.inserted_id),
            "channels": channels,
            "goal": goal_line[:200],
        },
    )

    return StrategyAIResponse(
        strategy=StrategyRead.model_validate(saved),
        planMarkdown=plan_markdown,
    )


@router.post(
    "/strategy/adapt",
    response_model=StrategyAIResponse,
    summary="Generate Plan B for an underperforming strategy",
)
async def adapt_strategy(
    payload: StrategyAdaptRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StrategyAIResponse:
    strategy = await get_doc_or_404(db.strategies, payload.strategy_id)
    client_id = str(strategy["clientId"])
    kb = await get_client_context(db, client_id)

    prompt = (
        f"The current strategy (v{strategy['version']}) may be underperforming.\n\n"
        f"## Current goal\n{strategy['goal']}\n\n"
        f"## Current plan\n{strategy['planMarkdown']}\n\n"
        f"## Client knowledge base\n{kb}\n\n"
        "Propose a different Plan B approach in markdown. Explain why it should work "
        "better given the data, what to stop doing, what to start, revised ₹ budgets, "
        "and new KPI targets. Include **Channels:** and **KPIs:** lines at the end."
    )

    try:
        plan_markdown = await generate_text(
            prompt, max_tokens=2500, **_cascade_ctx(db, _user, client_id, "strategy_adapt")
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    client_oid = parse_object_id(client_id, "clientId")
    version = await _next_strategy_version(db, client_oid)
    await _archive_active_strategies(db, client_oid)
    channels, kpis = _parse_channels_and_kpis(plan_markdown)
    user_oid = _user["_id"]

    doc = {
        "clientId": client_oid,
        "version": version,
        "goal": f"Plan B (from v{strategy['version']}): {strategy['goal']}"[:200],
        "planMarkdown": plan_markdown,
        "channels": channels,
        "kpis": kpis,
        "status": "active",
        "createdBy": user_oid,
        "createdAt": utc_now(),
    }
    result = await db.strategies.insert_one(doc)
    saved = await get_doc_or_404(db.strategies, str(result.inserted_id))

    return StrategyAIResponse(
        strategy=StrategyRead.model_validate(saved),
        planMarkdown=plan_markdown,
    )


@router.post(
    "/campaign-brief",
    response_model=CampaignBriefResponse,
    summary="Generate a structured campaign brief",
)
async def campaign_brief(
    payload: CampaignBriefRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CampaignBriefResponse:
    context = ""
    if payload.client_id:
        context = f"\n\nClient knowledge base:\n{await get_client_context(db, payload.client_id)}"

    prompt = (
        f"Create a structured campaign brief for this goal: {payload.goal}{context}\n\n"
        "Return ONLY valid JSON with this exact shape:\n"
        "{\n"
        '  "name": "string",\n'
        '  "objective": "string",\n'
        '  "audience": "string",\n'
        '  "channelsBudget": [{"channel":"string","budgetInr":number,"rationale":"string"}],\n'
        '  "adAngles": ["angle1","angle2","angle3"],\n'
        '  "offer": "string",\n'
        '  "timeline": "string",\n'
        '  "keyKpi": "string"\n'
        "}\n"
        "Use ₹ amounts realistic for Gujarat SMB clients."
    )

    try:
        data = await generate_json(
            prompt, max_tokens=1500, **_cascade_ctx(db, _user, payload.client_id, "campaign_brief")
        )
        return CampaignBriefResponse.model_validate(data)
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post(
    "/content-week",
    response_model=ContentWeekResponse,
    summary="Generate a 7-day content plan",
    description=(
        "Returns a strict JSON week plan. When `clientId` is provided, each post is "
        "saved to the `content` collection."
    ),
)
async def content_week(
    payload: ContentWeekRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContentWeekResponse:
    context, client_oid = await _resolve_business_context(
        db,
        client_id=payload.client_id,
        business=payload.business,
    )

    prompt = (
        f"Create a 7-day social content plan for:\n{context}\n\n"
        "Return ONLY a JSON array with exactly 7 objects:\n"
        '[{"day":"MON","posts":[{"platform":"ig|fb|wa|google","idea":"...","caption":"..."}]}]\n'
        "Include 1-2 posts per day. Captions should be ready to publish, India-aware, "
        "with emojis where appropriate. Platforms must be one of: ig, fb, wa, google."
    )

    try:
        data = await generate_json(
            prompt, max_tokens=3000, **_cascade_ctx(db, _user, payload.client_id, "content_week")
        )
        if not isinstance(data, list):
            raise AIServiceError("Expected a JSON array for content week")
        week = [ContentDayPlan.model_validate(day) for day in data]
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    saved_count = 0
    if client_oid is not None:
        week_of = date.today() - timedelta(days=date.today().weekday())
        for day_plan in week:
            for post in day_plan.posts:
                await db.content.insert_one(
                    {
                        "clientId": client_oid,
                        "weekOf": week_of.isoformat(),
                        "day": day_plan.day,
                        "platform": post.platform,
                        "idea": post.idea,
                        "caption": post.caption,
                        "status": "idea",
                        "scheduledAt": None,
                    }
                )
                saved_count += 1

    return ContentWeekResponse(week=week, savedCount=saved_count)


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    summary="Analyze client metrics and create insights",
    description=(
        "Pulls recent metrics for the client, returns 3–4 prioritized actions, "
        "and writes each as an `insights` document (good/warn/act)."
    ),
)
async def analyze_client(
    payload: AnalyzeRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AnalyzeResponse:
    kb = await get_client_context(db, payload.client_id, metrics_days=30)

    prompt = (
        f"Analyze marketing performance and recommend prioritized actions.\n\n"
        f"{kb}\n\n"
        "Return ONLY valid JSON:\n"
        "{\n"
        '  "summary": "2-3 sentence overview",\n'
        '  "actions": [\n'
        '    {"type":"good|warn|act","text":"specific action","priority":1}\n'
        "  ]\n"
        "}\n"
        "Provide 3-4 actions sorted by priority (1=highest). "
        "Types: good=keep doing, warn=watch closely, act=do now."
    )

    try:
        data = await generate_json(
            prompt, max_tokens=1500, **_cascade_ctx(db, _user, payload.client_id, "analyze")
        )
        summary = data.get("summary", "")
        actions_raw = data.get("actions", [])
        actions = [AnalyzeAction.model_validate(a) for a in actions_raw[:4]]
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    client_oid = parse_object_id(payload.client_id, "clientId")
    insight_ids: list[str] = []
    now = utc_now()

    for action in actions:
        approval_status = "pending" if action.type == "act" else "none"
        result = await db.insights.insert_one(
            {
                "clientId": client_oid,
                "type": action.type,
                "text": action.text,
                "sourceMetricIds": [],
                "category": "ai_analyze",
                "approval": {"status": approval_status},
                "createdAt": now,
            }
        )
        insight_ids.append(str(result.inserted_id))

    return AnalyzeResponse(
        clientId=payload.client_id,
        summary=summary,
        actions=actions,
        insightIds=insight_ids,
    )


@router.post("/crm/summarize-contact", response_model=ContactSummarizeResponse)
async def summarize_contact(
    payload: ContactSummarizeRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContactSummarizeResponse:
    """Summarize a CRM contact and suggest the next step."""
    contact = await get_doc_or_404(db.contacts, payload.contact_id)
    activities = (
        await db.activities.find({"contactId": parse_object_id(payload.contact_id)})
        .sort("at", -1)
        .limit(15)
        .to_list(15)
    )
    timeline = "\n".join(
        f"- [{a.get('type', 'note').upper()}] {a.get('at', '')}: {a.get('body', '')[:200]}"
        for a in activities
    ) or "No activities yet."
    user_prompt = (
        f"Contact: {contact.get('name')}\n"
        f"Email: {contact.get('email', '')} | Phone: {contact.get('phone', '')}\n"
        f"WhatsApp: {contact.get('whatsapp', '')}\n"
        f"Source: {contact.get('source', '')}\n"
        f"Stage: {contact.get('lifecycleStage', 'lead')} | Score: {contact.get('score', 0)}\n"
        f"Tags: {', '.join(contact.get('tags', []))}\n\n"
        f"Activity timeline:\n{timeline}\n\n"
        "Return JSON only:\n"
        '{"summary":"2-3 sentence summary referencing client offerings","nextStep":"one concrete next action"}\n'
        "Be specific for Indian SMB context (WhatsApp, local language, ₹ budgets)."
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            str(contact["clientId"]),
            ROLE_CRM,
            user_prompt,
            max_tokens=800,
            feature="crm_summarize",
            user=_user,
        )
        summary = data.get("summary", "Unable to summarize.")
        next_step = data.get("nextStep", data.get("next_step", "Follow up via WhatsApp."))
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    return ContactSummarizeResponse(
        contactId=payload.contact_id,
        summary=summary,
        nextStep=next_step,
        contextUsed=ctx_used,
    )


@router.post("/crm/summarize-deal", response_model=DealSummarizeResponse)
async def summarize_deal(
    payload: DealSummarizeRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealSummarizeResponse:
    """Summarize a CRM deal and suggest the next step."""
    deal = await get_doc_or_404(db.deals, payload.deal_id)
    contact_name = ""
    contact_id = deal.get("contactId")
    if contact_id:
        contact = await db.contacts.find_one({"_id": contact_id})
        contact_name = contact.get("name", "") if contact else ""
    activities_block = "No linked contact activity."
    if contact_id:
        activities = (
            await db.activities.find({"contactId": contact_id})
            .sort("at", -1)
            .limit(10)
            .to_list(10)
        )
        if activities:
            activities_block = "\n".join(
                f"- [{a.get('type', 'note').upper()}] {a.get('at', '')}: {a.get('body', '')[:180]}"
                for a in activities
            )
    user_prompt = (
        f"Deal: {deal.get('title')}\n"
        f"Value: ₹{deal.get('value', 0):,.0f} | Stage: {deal.get('stage')} | "
        f"Probability: {deal.get('probability', 0)}% | Status: {deal.get('status')}\n"
        f"Expected close: {deal.get('expectedClose', 'TBD')}\n"
        f"Contact: {contact_name or 'None linked'}\n"
        f"Lost reason: {deal.get('lostReason') or '—'}\n\n"
        f"Recent contact activity:\n{activities_block}\n\n"
        "Return JSON only:\n"
        '{"summary":"2-3 sentence deal summary","nextStep":"one concrete next action for the rep"}\n'
        "Flag risk if deal is stalling. Be specific for Indian agency SMB context."
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            str(deal["clientId"]),
            ROLE_CRM,
            user_prompt,
            max_tokens=800,
            feature="crm_summarize",
            user=_user,
        )
        summary = data.get("summary", "Unable to summarize.")
        next_step = data.get("nextStep", data.get("next_step", "Schedule a follow-up call."))
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    return DealSummarizeResponse(
        dealId=payload.deal_id,
        summary=summary,
        nextStep=next_step,
        contextUsed=ctx_used,
    )


@router.post("/crm/deals-at-risk", response_model=DealsAtRiskResponse)
async def deals_at_risk(
    payload: DealsAtRiskRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealsAtRiskResponse:
    """Identify at-risk deals and recommend actions."""
    query: dict = {
        "clientId": parse_object_id(payload.client_id, "clientId"),
        "status": "open",
    }
    if payload.pipeline_id:
        query["pipelineId"] = parse_object_id(payload.pipeline_id, "pipelineId")

    deals = await db.deals.find(query).sort("expectedClose", 1).limit(30).to_list(30)
    pkg = await prepare_client_ai(db, payload.client_id)
    if not deals:
        return DealsAtRiskResponse(
            clientId=payload.client_id,
            summary="No open deals in this pipeline.",
            atRiskDeals=[],
            actions=["Add deals to the pipeline to track revenue."],
            contextUsed=pkg.context_used,
        )

    today = date.today()
    lines = []
    for d in deals:
        exp = d.get("expectedClose")
        days_to_close = (exp - today).days if exp else None
        lines.append(
            f"- {d.get('title')} | ₹{d.get('value', 0):,.0f} | stage={d.get('stage')} "
            f"| prob={d.get('probability', 0)}% | expectedClose={exp or 'unset'} "
            f"| daysToClose={days_to_close if days_to_close is not None else 'n/a'}"
        )
    deals_block = "\n".join(lines)

    user_prompt = (
        f"Open deals pipeline:\n{deals_block}\n\n"
        "Identify deals at risk (stalled, low probability, overdue close date, large value stuck early).\n"
        "Return JSON only:\n"
        '{"summary":"2-3 sentence overview referencing client services","atRiskDeals":[{"dealId":"...","title":"...","risk":"why at risk","recommendation":"specific action"}],"actions":["team-level action 1","action 2"]}\n'
        "Use deal titles from the list. For dealId use a placeholder matching title if id unknown.\n"
        "Be specific: WhatsApp follow-ups, proposal revisions, discount caps in ₹."
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_CRM,
            user_prompt,
            max_tokens=1200,
            feature="deals_at_risk",
            user=_user,
        )
        summary = data.get("summary", "Review open deals for stalled opportunities.")
        raw_risk = data.get("atRiskDeals", data.get("at_risk_deals", []))
        at_risk: list[AtRiskDeal] = []
        deal_by_title = {d.get("title", ""): str(d["_id"]) for d in deals}
        for item in raw_risk[:8]:
            title = item.get("title", "Deal")
            did = item.get("dealId") or deal_by_title.get(title, "")
            at_risk.append(
                AtRiskDeal(
                    dealId=did,
                    title=title,
                    risk=item.get("risk", "Needs attention"),
                    recommendation=item.get(
                        "recommendation", "Schedule a follow-up this week."
                    ),
                )
            )
        actions = data.get("actions", [])
        if isinstance(actions, list):
            actions = [str(a) for a in actions[:5]]
        else:
            actions = []
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    return DealsAtRiskResponse(
        clientId=payload.client_id,
        summary=summary,
        atRiskDeals=at_risk,
        actions=actions,
        contextUsed=ctx_used,
    )


@router.post("/forms/write-copy", response_model=FormCopyResponse)
async def write_form_copy(
    payload: FormCopyRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FormCopyResponse:
    """Generate marketing copy for a lead capture form."""
    form_ctx = payload.name or "Lead form"
    if payload.form_id:
        try:
            form = await get_doc_or_404(db.forms, payload.form_id)
            form_ctx = form.get("name", form_ctx)
            payload.field_labels = [f.get("label", "") for f in form.get("fields", [])]
        except HTTPException:
            pass

    labels = ", ".join(payload.field_labels) if payload.field_labels else "name, email, phone"
    user_prompt = (
        f"Form: {form_ctx}\nFields: {labels}\nExtra context: {payload.context or 'none'}\n\n"
        "Write concise, conversion-focused copy using client services and USPs.\n"
        "Return JSON only:\n"
        '{"headline":"...","description":"1-2 sentences","fieldPlaceholders":{"name":"...","email":"..."},'
        '"submitButton":"...","consentText":"DPDP-compliant consent under India DPDP Act 2023"}\n'
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_COPY,
            user_prompt,
            max_tokens=900,
            feature="form_copy",
            user=_user,
        )
        return FormCopyResponse(
            headline=data.get("headline", "Get in touch"),
            description=data.get("description", ""),
            fieldPlaceholders=data.get("fieldPlaceholders", {}),
            submitButton=data.get("submitButton", "Submit"),
            consentText=data.get("consentText", ""),
            contextUsed=ctx_used,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/landing-pages/write-copy", response_model=LandingPageCopyResponse)
async def write_landing_page_copy(
    payload: LandingPageCopyRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> LandingPageCopyResponse:
    """Generate block copy for a landing page."""
    blocks_ctx = payload.block_types or ["hero", "text", "form", "cta"]
    page_name = payload.name or "Landing page"
    if payload.page_id:
        try:
            page = await get_doc_or_404(db.landing_pages, payload.page_id)
            page_name = page.get("name", page_name)
            blocks_ctx = [b.get("type", "text") for b in page.get("blocks", [])]
        except HTTPException:
            pass

    user_prompt = (
        f"Landing page: {page_name}\nBlock types: {', '.join(blocks_ctx)}\n"
        f"Context: {payload.context or 'lead generation'}\n\n"
        "Return JSON only with a blocks array. Each block: {type, props}.\n"
        "Reference client services and USPs in headlines.\n"
        '{"blocks":[{"type":"hero","props":{"headline":"...","subheadline":"...","ctaText":"..."}}]}'
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_COPY,
            user_prompt,
            max_tokens=1500,
            feature="landing_copy",
            user=_user,
        )
        blocks = data.get("blocks", [])
        if not isinstance(blocks, list):
            blocks = []
        return LandingPageCopyResponse(blocks=blocks[:12], contextUsed=ctx_used)
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/funnels/design", response_model=FunnelDesignResponse)
async def design_funnel(
    payload: FunnelDesignRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FunnelDesignResponse:
    """Design a marketing funnel to achieve a stated goal."""
    client_ctx = ""
    try:
        client_ctx = await get_client_context(db, payload.client_id)
    except HTTPException:
        client_ctx = "Client context unavailable."

    client_oid = parse_object_id(payload.client_id, "clientId")
    pages = await db.landing_pages.find({"clientId": client_oid}).limit(10).to_list(10)
    forms = await db.forms.find({"clientId": client_oid}).limit(10).to_list(10)
    pages_list = ", ".join(f"{p.get('slug')} ({p.get('name')})" for p in pages) or "none"
    forms_list = ", ".join(f"{p['_id']} ({p.get('name')})" for p in forms) or "none"

    prompt = (
        f"You are Novaro funnel strategist for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\n"
        f"Goal: {payload.goal}\n\n"
        f"Available landing pages (use slug as ref for page steps): {pages_list}\n"
        f"Available forms (use id as ref for form steps): {forms_list}\n\n"
        "Design a step-by-step marketing funnel. Step types: page, form, email, wait, condition.\n"
        "- page ref = landing page slug\n"
        "- form ref = form id\n"
        "- email ref = email template name e.g. welcome-series\n"
        "- wait ref = duration e.g. 2d or 48h\n"
        "- condition ref = rule e.g. has_tag:form-lead or stage:mql\n\n"
        "Return JSON only:\n"
        '{"name":"Funnel name","rationale":"why this flow works","steps":'
        '[{"id":"s1","type":"page","ref":"slug-here","label":"Visit landing page"},...]}\n'
        "Include 4-7 steps. Prefer existing page/form refs when available. Indian SMB context."
    )
    try:
        data = await generate_json(
            prompt, max_tokens=1200, **_cascade_ctx(db, _user, payload.client_id, "funnel_design")
        )
        raw_steps = data.get("steps", [])
        steps: list[FunnelDesignStep] = []
        for i, s in enumerate(raw_steps[:10]):
            steps.append(
                FunnelDesignStep(
                    id=s.get("id", f"s{i + 1}"),
                    type=s.get("type", "page"),
                    ref=str(s.get("ref", "")),
                    label=s.get("label", s.get("type", "Step").title()),
                )
            )
        return FunnelDesignResponse(
            name=data.get("name", "AI-designed funnel"),
            steps=steps,
            rationale=data.get("rationale", ""),
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/email/write", response_model=EmailWriteResponse)
async def write_email(
    payload: EmailWriteRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailWriteResponse:
    from app.services.email_html import compile_blocks_to_html

    user_prompt = (
        f"Goal: {payload.goal or 'Engage leads'}\nTone: {payload.tone}\n\n"
        "Return JSON with MJML-style blocks for an email builder:\n"
        '{"subject":"...","blocks":[{"id":"b1","type":"header","props":{"text":"..."}}]}\n'
        "Reference client offerings and USPs. Use {{name}} for personalization."
    )
    try:
        data, ctx_used, guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_EMAIL,
            user_prompt,
            max_tokens=1500,
            feature="email",
            user=_user,
        )
        blocks = data.get("blocks", [])
        html = compile_blocks_to_html(blocks) if blocks else ""
        from app.services.ai_guardrails.runner import run_guardrails_on_output

        guardrails = await run_guardrails_on_output(
            db,
            team_id=_user["teamId"],
            feature="email",
            output_text=f"{data.get('subject', '')}\n{html}\n{json.dumps(blocks, default=str)}",
            client_id=payload.client_id,
            context_used=ctx_used,
            content_type="email",
        )
        return EmailWriteResponse(
            subject=data.get("subject", "Update from Novaro"),
            blocks=blocks,
            html=html,
            contextUsed=ctx_used,
            guardrails=guardrails,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/email/subject-lines", response_model=SubjectLinesResponse)
async def subject_line_variants(
    payload: SubjectLinesRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SubjectLinesResponse:
    user_prompt = (
        f"Email context: {payload.context or 'Marketing email'}\n"
        f"Current subject: {payload.current_subject or 'none'}\n\n"
        "Write 3 distinct subject lines referencing client services.\n"
        'Return JSON only: {"variants":["line 1","line 2","line 3"]}\n'
        "Keep under 60 chars. Indian English OK. No spammy ALL CAPS."
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_EMAIL,
            user_prompt,
            max_tokens=400,
            feature="email_subject",
            user=_user,
        )
        variants = data.get("variants", [])[:3]
        return SubjectLinesResponse(variants=[str(v) for v in variants], contextUsed=ctx_used)
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/messaging/draft-reply", response_model=DraftReplyResponse)
async def draft_reply(
    payload: DraftReplyRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DraftReplyResponse:
    from app.utils.crud import get_doc_or_404, parse_object_id

    contact = await get_doc_or_404(db.contacts, payload.contact_id)
    client_ctx = ""
    try:
        client_ctx = await get_client_context(db, payload.client_id)
    except HTTPException:
        client_ctx = ""

    recent: list[str] = []
    cursor = db.messages.find(
        {
            "clientId": parse_object_id(payload.client_id),
            "contactId": parse_object_id(payload.contact_id),
            "channel": payload.channel,
        }
    ).sort("createdAt", -1).limit(8)
    async for msg in cursor:
        direction = msg.get("direction", "outbound")
        label = "Customer" if direction == "inbound" else "Agent"
        recent.append(f"{label}: {msg.get('body', '')}")

    thread = "\n".join(reversed(recent)) or payload.context or "No prior messages."
    prompt = (
        f"You are Novaro inbox assistant for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\nChannel: {payload.channel}\n"
        f"Contact: {contact.get('name', 'Lead')}\n\nRecent thread:\n{thread}\n\n"
        "Draft a concise, helpful reply (max 320 chars for SMS, 500 for WhatsApp).\n"
        'Return JSON only: {"reply":"..."}\n'
        "Use Indian English, ₹ if relevant, no markdown."
    )
    try:
        data = await generate_json(
            prompt, max_tokens=400, **_cascade_ctx(db, _user, payload.client_id, "thread_summary")
        )
        return DraftReplyResponse(reply=data.get("reply", "Thanks for reaching out!"))
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/messaging/write-broadcast", response_model=WriteBroadcastResponse)
async def write_broadcast(
    payload: WriteBroadcastRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WriteBroadcastResponse:
    client_ctx = ""
    try:
        client_ctx = await get_client_context(db, payload.client_id)
    except HTTPException:
        client_ctx = ""

    max_len = 160 if payload.channel == "sms" else 500
    prompt = (
        f"You are Novaro messaging copywriter for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\nChannel: {payload.channel}\nOffer: {payload.offer}\n"
        f"Tone: {payload.tone}\n\n"
        f"Write a broadcast message (max {max_len} chars) with DPDP-compliant opt-in tone.\n"
        "Use {{name}} for personalization. Include clear CTA.\n"
        'Return JSON: {"body":"...","templateName":"optional_wa_template","variables":["var1"]}\n'
        "For WhatsApp, suggest an approved-style template name if useful."
    )
    try:
        data = await generate_json(
            prompt, max_tokens=500, **_cascade_ctx(db, _user, payload.client_id, "messaging_broadcast")
        )
        return WriteBroadcastResponse(
            body=data.get("body", f"Hi {{name}}, check out {payload.offer}!"),
            templateName=data.get("templateName", ""),
            variables=data.get("variables", []),
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/workflows/build", response_model=WorkflowBuildResponse)
async def build_workflow(
    payload: WorkflowBuildRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WorkflowBuildResponse:
    client_ctx = ""
    try:
        client_ctx = await get_client_context(db, payload.client_id)
    except HTTPException:
        client_ctx = ""

    prompt = (
        f"You are Novaro automation architect for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\nGoal: {payload.goal}\n\n"
        "Design a marketing workflow. Return JSON only:\n"
        '{"name":"...","trigger":{"type":"form_submit|tag_added|stage_change|new_contact|datetime|webhook",'
        '"config":{}},"steps":[{"id":"s1","type":"action|delay|condition|branch","label":"...",'
        '"config":{}}],"rationale":"..."}\n\n'
        "Trigger config examples:\n"
        '- form_submit: {"formId":""}\n'
        '- tag_added: {"tag":"form-lead"}\n'
        '- stage_change: {"toStage":"mql"}\n'
        '- datetime: {"repeat":"daily","at":"09:00","segmentId":""}\n'
        '- webhook: {"key":"secret"}\n\n'
        "Action step config: {\"action\":\"send_email|send_sms|send_whatsapp|add_tag|remove_tag|"
        "change_stage|create_task|notify_team|call_webhook\", ...params}\n"
        "Delay config: {\"duration\":\"1h\"} (m/h/d). Condition: {\"field\":\"lifecycleStage\","
        '"op":"eq","value":"lead"}. Branch: {"condition":{...},"trueStepId":"s2","falseStepId":"s3"}.\n'
        "Use 3-6 steps. Indian SMB context. DPDP-aware messaging."
    )
    try:
        data = await generate_json(
            prompt, max_tokens=1800, **_cascade_ctx(db, _user, payload.client_id, "workflow_build")
        )
        steps = data.get("steps", [])
        for i, s in enumerate(steps):
            if not s.get("id"):
                s["id"] = f"s{i + 1}"
        return WorkflowBuildResponse(
            name=data.get("name", "AI Workflow"),
            trigger=data.get("trigger", {"type": "new_contact", "config": {}}),
            steps=steps,
            rationale=data.get("rationale", ""),
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/social/week-posts", response_model=SocialWeekPostsResponse)
async def generate_week_posts(
    payload: SocialWeekPostsRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialWeekPostsResponse:
    from datetime import datetime, timedelta

    client_oid = parse_object_id(payload.client_id)
    start = payload.start_date or date.today().isoformat()
    user_prompt = (
        f"Theme: {payload.theme or 'General brand awareness'}\n"
        f"Week starting: {start}\n\n"
        "Generate 7 posts (MON-SUN) referencing client offerings and USPs. Return JSON:\n"
        '{"posts":[{"day":"MON","platform":"ig|fb|linkedin|google","content":"...",'
        '"scheduledAt":"09:00","accountPlatforms":["ig","fb"]}]}\n'
        "Captions ready to publish, India-aware, emojis OK."
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_SOCIAL,
            user_prompt,
            max_tokens=2500,
            feature="social",
            user=_user,
        )
        items = [SocialWeekPostItem.model_validate(p) for p in data.get("posts", [])[:7]]
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    saved = 0
    if client_oid is not None:
        week_start = date.fromisoformat(start)
        day_map = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}
        accounts: dict[str, ObjectId] = {}
        async for acc in db.social_accounts.find({"clientId": client_oid, "status": "connected"}):
            accounts[acc.get("platform", "")] = acc["_id"]

        for item in items:
            day_offset = day_map.get(item.day.upper(), saved)
            sched_date = week_start + timedelta(days=day_offset)
            time_part = item.scheduled_at or "09:00"
            try:
                hh, mm = time_part.split(":")
                sched_dt = datetime.combine(
                    sched_date, datetime.min.time().replace(hour=int(hh), minute=int(mm))
                )
            except ValueError:
                sched_dt = datetime.combine(sched_date, datetime.min.time().replace(hour=9))

            acct_ids = []
            for p in item.account_platforms or [item.platform]:
                if p in accounts:
                    acct_ids.append(accounts[p])
            if not acct_ids and item.platform in accounts:
                acct_ids = [accounts[item.platform]]

            await db.social_posts.insert_one(
                {
                    "clientId": client_oid,
                    "accountIds": acct_ids,
                    "content": item.content,
                    "media": [],
                    "scheduledAt": sched_dt,
                    "status": "draft",
                    "stats": {},
                    "approval": {"status": "none"},
                    "externalIds": {},
                    "createdAt": utc_now(),
                }
            )
            saved += 1

    return SocialWeekPostsResponse(posts=items, savedCount=saved, contextUsed=ctx_used)


@router.post("/social/reply-comment", response_model=SocialReplyCommentResponse)
async def reply_to_comment(
    payload: SocialReplyCommentRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialReplyCommentResponse:
    user_prompt = (
        f"Platform: {payload.platform}\n"
        f"Post context: {payload.post_context or 'Brand post'}\n"
        f"Comment: {payload.comment_body}\n"
        f"Tone: {payload.tone}\n\n"
        "Write a helpful, on-brand reply using client voice guidelines. Return JSON: {\"reply\":\"...\"}\n"
        "Max 280 chars. Indian English OK."
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_SOCIAL_COMMUNITY,
            user_prompt,
            max_tokens=300,
            feature="social_reply",
            reply=data.get("reply", "Thanks for your comment!"),
            contextUsed=ctx_used,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


async def _studio_user_prompt(
    db: AsyncIOMotorDatabase, payload: StudioGenerateRequest
) -> tuple[str, str]:
    """Return (role, user_prompt) for studio generation."""
    from app.services.brand_context import format_brand_context, get_brand_kit

    kit = await get_brand_kit(db, payload.client_id)
    brand_ctx = format_brand_context(kit)
    tone = payload.tone or (kit or {}).get("voice", "professional, friendly")
    kind = payload.kind.lower()

    if kind == "caption":
        role = ROLE_STUDIO
        user = (
            f"{brand_ctx}\n\nPlatform: {payload.platform}\nTopic: {payload.topic}\n"
            f"Context: {payload.context}\nTone: {tone}\n\n"
            'Write 3 caption variants. Return JSON: {"output":"best","variants":["v1","v2","v3"]}'
        )
    elif kind == "ad_copy":
        role = ROLE_STUDIO_ADS
        user = (
            f"{brand_ctx}\n\nProduct/offer: {payload.topic}\nContext: {payload.context}\n"
            f"Tone: {tone}\n\n"
            'Return JSON: {"output":"primary text","variants":["headline 1","headline 2","description"]}'
        )
    elif kind == "blog_draft":
        role = ROLE_STUDIO_BLOG
        user = (
            f"{brand_ctx}\n\nTopic: {payload.topic}\nBrief: {payload.context}\nTone: {tone}\n\n"
            'Return JSON: {"output":"# Title\\n\\nFull markdown body..."}'
        )
    elif kind in ("repurpose", "long_to_short"):
        role = ROLE_STUDIO_REPURPOSE
        user = (
            f"{brand_ctx}\n\nLong-form:\n{payload.long_form or payload.context}\n"
            f"Platform: {payload.platform}\nTone: {tone}\n\n"
            'Return JSON: {"output":"main","variants":["IG","LinkedIn","WhatsApp"]}'
        )
    else:
        role = ROLE_STUDIO
        user = f"{brand_ctx}\n\nTask ({kind}): {payload.topic}\n{payload.context}"
    return role, user


@router.post("/studio/generate", response_model=StudioGenerateResponse)
async def studio_generate(
    payload: StudioGenerateRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StudioGenerateResponse:
    role, user_prompt = await _studio_user_prompt(db, payload)
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            role,
            user_prompt,
            max_tokens=2500,
            feature="studio",
            user=_user,
        )
        return StudioGenerateResponse(
            kind=payload.kind,
            output=data.get("output", ""),
            variants=[str(v) for v in data.get("variants", [])[:5]],
            contextUsed=ctx_used,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/studio/caption", response_model=StudioGenerateResponse)
async def studio_caption(
    payload: StudioGenerateRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StudioGenerateResponse:
    return await studio_generate(payload.model_copy(update={"kind": "caption"}), _user, db)


@router.post("/studio/ad-copy", response_model=StudioGenerateResponse)
async def studio_ad_copy(
    payload: StudioGenerateRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StudioGenerateResponse:
    return await studio_generate(payload.model_copy(update={"kind": "ad_copy"}), _user, db)


@router.post("/studio/blog-draft", response_model=StudioGenerateResponse)
async def studio_blog_draft(
    payload: StudioGenerateRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StudioGenerateResponse:
    return await studio_generate(payload.model_copy(update={"kind": "blog_draft"}), _user, db)


@router.post("/studio/repurpose", response_model=StudioGenerateResponse)
async def studio_repurpose(
    payload: StudioGenerateRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StudioGenerateResponse:
    return await studio_generate(payload.model_copy(update={"kind": "repurpose"}), _user, db)


@router.post("/studio/generate-image", response_model=StudioImageGenerateResponse)
async def studio_generate_image(
    payload: StudioImageGenerateRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StudioImageGenerateResponse:
    """Claude writes prompt → free provider renders → caption/alt → asset library."""
    from app.services.ai_image import generate_client_image
    from app.services.audit import log_audit

    try:
        result = await generate_client_image(
            db,
            client_id=payload.client_id,
            brief=payload.brief or payload.prompt or "On-brand social media image",
            team_id=user["teamId"],
            user_id=user.get("_id"),
            width=payload.width,
            height=payload.height,
            negative_prompt=payload.negative_prompt,
            style=payload.style,
            seed=payload.seed,
            variation_count=payload.variation_count,
            brand_overlay=payload.brand_overlay,
            skip_enhance=payload.skip_enhance or bool(payload.prompt),
            upscale=payload.upscale,
            premium=payload.premium,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    await log_audit(
        db,
        user=user,
        action="create",
        resource="assets",
        resource_id=result["assetId"],
        client_id=payload.client_id,
        meta={"source": "ai_image", "provider": result["imageProvider"]},
    )
    return StudioImageGenerateResponse.model_validate(result)


@router.post("/seo/suggest-keywords", response_model=SuggestKeywordsResponse)
async def suggest_keywords(
    payload: SuggestKeywordsRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SuggestKeywordsResponse:
    user_prompt = (
        f"Locale: {payload.locale}\nSeed topic: {payload.seed or 'digital marketing services'}\n\n"
        "Suggest 10 local SEO keywords for this client's services. Return JSON:\n"
        '{"keywords":[{"keyword":"...","volume":1200,"difficulty":"medium","intent":"commercial"}]}'
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_SEO,
            user_prompt,
            max_tokens=1200,
            feature="seo",
            user=_user,
        )
        return SuggestKeywordsResponse(keywords=data.get("keywords", [])[:10], contextUsed=ctx_used)
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/seo/gbp-post", response_model=GbpPostWriteResponse)
async def write_gbp_post(
    payload: GbpPostWriteRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GbpPostWriteResponse:
    from app.services.brand_context import format_brand_context, get_brand_kit

    kit = await get_brand_kit(db, payload.client_id)
    brand_ctx = format_brand_context(kit)

    user_prompt = (
        f"{brand_ctx}\n\nTopic: {payload.topic}\nOffer: {payload.offer}\nTone: {payload.tone}\n\n"
        "Write a Google Business Profile post referencing client services. Return JSON:\n"
        '{"summary":"...","callToAction":"LEARN_MORE","variants":["alt 1","alt 2"]}'
    )
    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_GBP,
            user_prompt,
            max_tokens=800,
            feature="gbp_post",
            user=_user,
        )
        return GbpPostWriteResponse(
            summary=data.get("summary", ""),
            callToAction=data.get("callToAction", "LEARN_MORE"),
            variants=[str(v) for v in data.get("variants", [])[:3]],
            contextUsed=ctx_used,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/ads/optimize", response_model=AdsOptimizeResponse)
async def optimize_ads(
    payload: AdsOptimizeRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AdsOptimizeResponse:
    """Flag weak ad sets and propose budget shifts — writes pending insights for approval."""
    from app.models.common import utc_now

    client_oid = parse_object_id(payload.client_id, "clientId")
    ad_sets = await db.ad_sets.find({"clientId": client_oid}).sort("roas", 1).to_list(50)
    campaigns = {
        str(c["_id"]): c
        for c in await db.ad_campaigns.find({"clientId": client_oid}).to_list(100)
    }

    if not ad_sets:
        pkg = await prepare_client_ai(db, payload.client_id)
        return AdsOptimizeResponse(
            summary="No ad sets synced yet. Run ads sync first.",
            proposals=[],
            insightIds=[],
            contextUsed=pkg.context_used,
        )

    lines = []
    for s in ad_sets[:12]:
        camp = campaigns.get(str(s.get("adCampaignId")), {})
        lines.append(
            f"- {s.get('name')} | campaign={camp.get('name','?')} | "
            f"spend=₹{s.get('spend',0):,.0f} | ROAS={s.get('roas',0)} | "
            f"CPA=₹{s.get('cpa',0):,.0f} | status={s.get('status')} | id={s['_id']}"
        )

    user_prompt = (
        f"Focus metric: {payload.focus}\n\nAd sets (worst ROAS first):\n"
        + "\n".join(lines)
        + "\n\nPropose 2-4 optimizations aligned with client goals and services. Return JSON:\n"
        '{"summary":"2 sentences","proposals":[{"kind":"pause","targetType":"ad_set",'
        '"targetId":"<id>","text":"...","payload":{}}]}\n'
        "Use exact targetId from list. Never propose auto-execution."
    )

    try:
        data, ctx_used, _guardrails = await client_aware_json(
            db,
            payload.client_id,
            ROLE_ADS,
            user_prompt,
            max_tokens=1500,
            feature="ads_optimize",
            user=_user,
        )
        summary = data.get("summary", "")
        proposals_raw = data.get("proposals", [])[:4]
        proposals = [AdsOptimizeProposal.model_validate(p) for p in proposals_raw]
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    now = utc_now()
    insight_ids: list[str] = []
    for prop in proposals:
        result = await db.insights.insert_one(
            {
                "clientId": client_oid,
                "type": "act" if prop.kind in ("pause", "shift") else "warn",
                "text": prop.text,
                "category": "ads_optimizer",
                "sourceMetricIds": [],
                "action": {
                    "kind": prop.kind,
                    "targetType": prop.target_type,
                    "targetId": prop.target_id,
                    "payload": prop.payload,
                },
                "approval": {"status": "pending"},
                "execution": {"status": "none"},
                "createdAt": now,
            }
        )
        insight_ids.append(str(result.inserted_id))

    return AdsOptimizeResponse(
        summary=summary,
        proposals=proposals,
        insightIds=insight_ids,
        contextUsed=ctx_used,
    )


@router.post("/reports/monthly-summary", response_model=MonthlySummaryResponse)
async def monthly_performance_summary(
    payload: MonthlySummaryRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MonthlySummaryResponse:
    """Summarize this month's performance for client-facing reports."""
    from app.services.attribution import compute_attribution
    from app.services.context import get_client_context

    kb = await get_client_context(db, payload.client_id, metrics_days=30)
    days_map = {"7d": 7, "30d": 30, "90d": 90, "6m": 180}
    attribution = await compute_attribution(
        db, payload.client_id, model="linear", days=days_map.get(payload.range, 30)  # type: ignore[arg-type]
    )
    attr_lines = "\n".join(
        f"- {c['channel']}/{c['source']}: credit {c['credit']}, revenue ₹{c.get('revenue', 0):,.0f}"
        for c in attribution.get("credits", [])[:6]
    )

    prompt = (
        f"Write a client-facing monthly performance summary for a marketing agency report.\n\n"
        f"Client knowledge base:\n{kb}\n\n"
        f"Attribution (linear):\n{attr_lines or 'No attribution data'}\n\n"
        "Return ONLY valid JSON:\n"
        '{"summary":"3-4 sentence executive summary for the client",'
        '"highlights":["win 1","win 2","win 3"],'
        '"recommendations":["next step 1","next step 2"]}\n'
        "Tone: professional, plain English, ₹ for currency, suitable for PDF report cover letter."
    )

    try:
        data = await generate_json(
            prompt, max_tokens=1200, **_cascade_ctx(db, _user, payload.client_id, "report_summary")
        )
        return MonthlySummaryResponse(
            summary=data.get("summary", ""),
            highlights=[str(h) for h in data.get("highlights", [])[:5]],
            recommendations=[str(r) for r in data.get("recommendations", [])[:4]],
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/reviews/draft-reply", response_model=ReviewReplyDraftResponse)
async def draft_review_reply(
    payload: ReviewReplyDraftRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ReviewReplyDraftResponse:
    from app.utils.crud import get_doc_or_404

    review = await get_doc_or_404(db.reviews, payload.review_id)
    client_ctx = ""
    try:
        client_ctx = await get_client_context(db, payload.client_id)
    except HTTPException:
        client_ctx = ""

    prompt = (
        f"You are Novaro reputation manager drafting a public review reply.\n\n{client_ctx}\n\n"
        f"Platform: {review.get('source', 'google')}\n"
        f"Rating: {review.get('rating', 5)}/5\n"
        f"Author: {review.get('author', 'Customer')}\n"
        f"Review: {review.get('text', '')}\n\n"
        "Draft a professional, warm reply (max 500 chars). Thank the reviewer, address concerns "
        "if rating < 4, invite offline resolution when needed. DPDP-safe, no incentives for edits.\n"
        'Return JSON only: {"reply":"..."}'
    )
    try:
        data = await generate_json(
            prompt, max_tokens=400, **_cascade_ctx(db, _user, payload.client_id, "review_draft")
        )
        return ReviewReplyDraftResponse(reply=data.get("reply", "Thank you for your feedback!"))
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


# ── Translation / localization ──


@router.post("/translate", response_model=TranslateResponse)
async def translate_text(
    payload: TranslateRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TranslateResponse:
    from app.services.ai_translate import translate_content, SUPPORTED_LANGS

    if payload.target_lang not in SUPPORTED_LANGS:
        raise HTTPException(status_code=400, detail=f"Unsupported target language: {payload.target_lang}")
    translated, trace = await translate_content(
        db,
        text=payload.text,
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
        client_id=payload.client_id,
        team_id=user["teamId"],
        user_id=user.get("_id"),
        claude_check=payload.claude_check,
    )
    return TranslateResponse(
        translated=translated,
        sourceLang=payload.source_lang,
        targetLang=payload.target_lang,
        trace=trace,
    )


# ── Speech-to-text ──


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_voice(
    client_id: str = Query(..., alias="clientId"),
    contact_id: str | None = Query(None, alias="contactId"),
    file: UploadFile = File(...),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TranscribeResponse:
    from app.services.ai_transcribe import transcribe_audio
    from app.services.ai_data_query import summarize_transcript_to_activity
    from app.services.audit import log_audit

    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Audio too large (max 25MB)")
    result = await transcribe_audio(
        content,
        filename=file.filename or "audio.webm",
        mime_type=file.content_type or "audio/webm",
    )
    activity: dict = {}
    summary = ""
    trace: dict = {}
    if contact_id and result.get("text"):
        activity = await summarize_transcript_to_activity(
            db,
            client_id=client_id,
            contact_id=contact_id,
            transcript=result["text"],
            team_id=user["teamId"],
            user_id=user.get("_id"),
        )
        summary = activity.get("summary", "")
        trace = activity.get("trace", {})
        await db.activities.insert_one(
            {
                "clientId": parse_object_id(client_id),
                "contactId": parse_object_id(contact_id),
                "type": "call",
                "body": summary or result["text"][:500],
                "meta": {"transcript": result["text"][:2000], "provider": result.get("provider")},
                "at": utc_now(),
            }
        )
    await log_audit(
        db, user=user, action="create", resource="transcribe",
        resource_id=contact_id or client_id, client_id=client_id,
    )
    return TranscribeResponse(
        text=result.get("text", ""),
        language=result.get("language", "en"),
        provider=result.get("provider", ""),
        summary=summary,
        activity=activity,
        trace=trace,
    )


# ── Smart search / ask-your-data ──


@router.post("/query-data", response_model=DataQueryResponse)
async def query_client_data(
    payload: DataQueryRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DataQueryResponse:
    from app.services.ai_data_query import answer_data_query

    pkg = await prepare_client_ai(db, payload.client_id)
    answer, trace = await answer_data_query(
        db,
        client_id=payload.client_id,
        question=payload.question,
        team_id=user["teamId"],
        user_id=user.get("_id"),
    )
    return DataQueryResponse(
        answer=answer,
        trace=trace,
        contextUsed=pkg.context_used if pkg.client_id else None,
    )


# ── Free-only utility helpers ──


@router.post("/assets/alt-text", response_model=AltTextResponse)
async def generate_alt_text(
    payload: AltTextRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AltTextResponse:
    desc = payload.description
    if payload.asset_id:
        asset = await get_doc_or_404(db.assets, payload.asset_id)
        desc = asset.get("visionDescription") or asset.get("name", "")
    prompt = (
        f"Image context: {desc}\n\n"
        'Return JSON: {"altText":"accessible alt under 125 chars","tags":["tag1","tag2"]}'
    )
    data = await generate_json(
        prompt, max_tokens=200, **_cascade_ctx(db, user, payload.client_id, "alt_text")
    )
    return AltTextResponse(
        altText=data.get("altText", data.get("alt_text", desc[:125])),
        tags=[str(t) for t in (data.get("tags") or [])[:8]],
    )


@router.post("/tags/suggest", response_model=TagSuggestResponse)
async def suggest_tags(
    payload: TagSuggestRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TagSuggestResponse:
    prompt = (
        f"Content: {payload.content}\nContext: {payload.context}\n\n"
        'Return JSON: {"tags":["tag1","tag2","tag3"]}'
    )
    data = await generate_json(
        prompt, max_tokens=200, **_cascade_ctx(db, user, payload.client_id, "tag_suggest")
    )
    return TagSuggestResponse(tags=[str(t) for t in (data.get("tags") or [])[:10]])


@router.post("/messaging/sentiment", response_model=SentimentResponse)
async def inbox_sentiment(
    payload: SentimentRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SentimentResponse:
    prompt = (
        f"Message: {payload.text}\n\n"
        'Return JSON: {"sentiment":"positive|neutral|negative","score":0.0,"summary":"one line"}'
    )
    data = await generate_json(
        prompt, max_tokens=150, **_cascade_ctx(db, user, payload.client_id, "inbox_sentiment")
    )
    return SentimentResponse(
        sentiment=data.get("sentiment", "neutral"),
        score=float(data.get("score", 0)),
        summary=data.get("summary", ""),
    )


@router.post("/reviews/sentiment", response_model=SentimentResponse)
async def review_sentiment(
    payload: SentimentRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SentimentResponse:
    prompt = (
        f"Review: {payload.text}\n\n"
        'Return JSON: {"sentiment":"positive|neutral|negative","score":0.0,"summary":"one line"}'
    )
    data = await generate_json(
        prompt, max_tokens=150, **_cascade_ctx(db, user, payload.client_id, "review_sentiment")
    )
    return SentimentResponse(
        sentiment=data.get("sentiment", "neutral"),
        score=float(data.get("score", 0)),
        summary=data.get("summary", ""),
    )


@router.post("/messaging/intent", response_model=IntentResponse)
async def detect_intent(
    payload: IntentRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> IntentResponse:
    prompt = (
        f"Channel: {payload.channel}\nMessage: {payload.text}\n\n"
        'Return JSON: {"intent":"inquiry|complaint|booking|pricing|other",'
        '"confidence":0.9,"suggestedAction":"..."}'
    )
    data = await generate_json(
        prompt, max_tokens=200, **_cascade_ctx(db, user, payload.client_id, "intent_detection")
    )
    return IntentResponse(
        intent=data.get("intent", "other"),
        confidence=float(data.get("confidence", 0)),
        suggestedAction=data.get("suggestedAction", data.get("suggested_action", "")),
    )


@router.post("/extract", response_model=ExtractResponse)
async def extract_structured_data(
    payload: ExtractRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ExtractResponse:
    hint = payload.schema_hint or "name, email, phone, company, budget, message"
    prompt = (
        f"Extract structured fields from:\n{payload.text}\n\n"
        f"Fields: {hint}\nReturn JSON object with extracted fields only."
    )
    data = await generate_json(
        prompt, max_tokens=400, **_cascade_ctx(db, user, payload.client_id, "data_extraction")
    )
    return ExtractResponse(fields=data if isinstance(data, dict) else {})


@router.post("/crm/lead-score-rationale", response_model=LeadScoreRationaleResponse)
async def lead_score_rationale(
    payload: LeadScoreRationaleRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> LeadScoreRationaleResponse:
    contact = await get_doc_or_404(db.contacts, payload.contact_id)
    prompt = (
        f"Contact: {contact.get('name')}\nScore: {contact.get('score', 0)}\n"
        f"Stage: {contact.get('lifecycleStage')}\nTags: {contact.get('tags', [])}\n"
        f"Source: {contact.get('source', '')}\n\n"
        'Return JSON: {"rationale":"why this score","factors":["factor1","factor2"]}'
    )
    data, _, _guardrails = await client_aware_json(
        db, payload.client_id, ROLE_CRM, prompt, max_tokens=400,
        feature="lead_score_rationale", user=user,
    )
    factors = data.get("factors", [])
    return LeadScoreRationaleResponse(
        rationale=data.get("rationale", ""),
        factors=[str(f) for f in factors[:6]],
    )

