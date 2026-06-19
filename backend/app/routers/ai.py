"""AI-powered marketing endpoints powered by Claude."""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.ai import (
    AnalyzeAction,
    AnalyzeRequest,
    AnalyzeResponse,
    ContactSummarizeRequest,
    ContactSummarizeResponse,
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
from app.services.context import (
    format_client_context,
    get_client_doc,
    summarize_client_metrics,
)
from app.utils.crud import get_doc_or_404, parse_object_id

router = APIRouter(prefix="/ai", tags=["ai"])


def _ai_http_error(exc: AIServiceError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


def _messages_for_claude(stored: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [
        {"role": msg["role"], "content": msg["content"]}
        for msg in stored
        if msg.get("role") in ("user", "assistant")
    ]


async def _resolve_business_context(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str | None,
    business: Any | None,
) -> tuple[str, ObjectId | None]:
    if client_id:
        client = await get_client_doc(db, client_id)
        return format_client_context(client), parse_object_id(client_id, "clientId")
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
    user_oid = _user["_id"]
    now = utc_now()

    context_block = ""
    if payload.client_id:
        client = await get_client_doc(db, payload.client_id)
        metrics_summary = await summarize_client_metrics(db, payload.client_id)
        context_block = (
            f"\n\n--- Live client context ---\n"
            f"{format_client_context(client)}\n\n{metrics_summary}"
        )

    if payload.conversation_id:
        conv = await get_doc_or_404(db.conversations, payload.conversation_id)
    else:
        title = payload.message[:60] + ("…" if len(payload.message) > 60 else "")
        insert = await db.conversations.insert_one(
            {
                "userId": user_oid,
                "title": title,
                "messages": [],
                "createdAt": now,
                "updatedAt": now,
            }
        )
        conv = await get_doc_or_404(db.conversations, str(insert.inserted_id))

    user_message = Message(role="user", content=payload.message, ts=now)
    history = conv.get("messages", [])
    history.append(user_message.model_dump(by_alias=True, mode="json"))

    claude_messages = _messages_for_claude(history)

    if payload.stream:

        async def sse_generator():
            full_reply: list[str] = []
            try:
                async for chunk in stream_claude(claude_messages, system=SYS + context_block):
                    full_reply.append(chunk)
                    yield f"data: {json.dumps({'text': chunk})}\n\n"
            except AIServiceError as exc:
                yield f"data: {json.dumps({'error': str(exc)})}\n\n"
                return

            assistant = Message(
                role="assistant",
                content="".join(full_reply),
                ts=utc_now(),
            )
            history.append(assistant.model_dump(by_alias=True, mode="json"))
            await db.conversations.update_one(
                {"_id": parse_object_id(conv["_id"])},
                {"$set": {"messages": history, "updatedAt": utc_now()}},
            )
            yield f"data: {json.dumps({'conversationId': conv['_id'], 'done': True})}\n\n"

        return StreamingResponse(sse_generator(), media_type="text/event-stream")

    try:
        reply = await async_call_claude(
            claude_messages,
            system=SYS + context_block,
            max_tokens=1200,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    assistant = Message(role="assistant", content=reply, ts=utc_now())
    history.append(assistant.model_dump(by_alias=True, mode="json"))

    await db.conversations.update_one(
        {"_id": parse_object_id(conv["_id"])},
        {"$set": {"messages": history, "updatedAt": utc_now()}},
    )

    return ChatResponse(
        conversationId=conv["_id"],
        reply=reply,
        messages=[Message.model_validate(m) for m in history],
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
        plan_markdown = await generate_text(prompt, max_tokens=2500)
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
    client = await get_client_doc(db, client_id)
    metrics_summary = await summarize_client_metrics(db, client_id)

    prompt = (
        f"The current strategy (v{strategy['version']}) may be underperforming.\n\n"
        f"## Current goal\n{strategy['goal']}\n\n"
        f"## Current plan\n{strategy['planMarkdown']}\n\n"
        f"## Client\n{format_client_context(client)}\n\n"
        f"## Recent metrics\n{metrics_summary}\n\n"
        "Propose a different Plan B approach in markdown. Explain why it should work "
        "better given the data, what to stop doing, what to start, revised ₹ budgets, "
        "and new KPI targets. Include **Channels:** and **KPIs:** lines at the end."
    )

    try:
        plan_markdown = await generate_text(prompt, max_tokens=2500)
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
        client = await get_client_doc(db, payload.client_id)
        metrics_summary = await summarize_client_metrics(db, payload.client_id)
        context = f"\n\nClient context:\n{format_client_context(client)}\n\n{metrics_summary}"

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
        data = await generate_json(prompt, max_tokens=1500)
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
        data = await generate_json(prompt, max_tokens=3000)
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
    client = await get_client_doc(db, payload.client_id)
    metrics_summary = await summarize_client_metrics(db, payload.client_id, days=30)

    prompt = (
        f"Analyze marketing performance and recommend prioritized actions.\n\n"
        f"Client:\n{format_client_context(client)}\n\n"
        f"Metrics:\n{metrics_summary}\n\n"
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
        data = await generate_json(prompt, max_tokens=1500)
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
    client_ctx = ""
    try:
        client = await get_client_doc(db, str(contact["clientId"]))
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = "Client context unavailable."

    prompt = (
        f"You are Novaro CRM assistant for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\n"
        f"Contact: {contact.get('name')}\n"
        f"Email: {contact.get('email', '')} | Phone: {contact.get('phone', '')}\n"
        f"WhatsApp: {contact.get('whatsapp', '')}\n"
        f"Source: {contact.get('source', '')}\n"
        f"Stage: {contact.get('lifecycleStage', 'lead')} | Score: {contact.get('score', 0)}\n"
        f"Tags: {', '.join(contact.get('tags', []))}\n\n"
        f"Activity timeline:\n{timeline}\n\n"
        "Return JSON only:\n"
        '{"summary":"2-3 sentence summary","nextStep":"one concrete next action"}\n'
        "Be specific for Indian SMB context (WhatsApp, local language, ₹ budgets)."
    )
    try:
        data = await generate_json(prompt, max_tokens=800)
        summary = data.get("summary", "Unable to summarize.")
        next_step = data.get("nextStep", data.get("next_step", "Follow up via WhatsApp."))
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

    return ContactSummarizeResponse(
        contactId=payload.contact_id,
        summary=summary,
        nextStep=next_step,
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
    if not deals:
        return DealsAtRiskResponse(
            clientId=payload.client_id,
            summary="No open deals in this pipeline.",
            atRiskDeals=[],
            actions=["Add deals to the pipeline to track revenue."],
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

    client_ctx = ""
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = "Client context unavailable."

    prompt = (
        f"You are Novaro CRM assistant for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\n"
        f"Open deals pipeline:\n{deals_block}\n\n"
        "Identify deals at risk (stalled, low probability, overdue close date, large value stuck early).\n"
        "Return JSON only:\n"
        '{"summary":"2-3 sentence overview","atRiskDeals":[{"dealId":"...","title":"...","risk":"why at risk","recommendation":"specific action"}],"actions":["team-level action 1","action 2"]}\n'
        "Use deal titles from the list. For dealId use a placeholder matching title if id unknown.\n"
        "Be specific: WhatsApp follow-ups, proposal revisions, discount caps in ₹."
    )
    try:
        data = await generate_json(prompt, max_tokens=1200)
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
    )


@router.post("/forms/write-copy", response_model=FormCopyResponse)
async def write_form_copy(
    payload: FormCopyRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FormCopyResponse:
    """Generate marketing copy for a lead capture form."""
    client_ctx = ""
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = "Client context unavailable."

    form_ctx = payload.name or "Lead form"
    if payload.form_id:
        try:
            form = await get_doc_or_404(db.forms, payload.form_id)
            form_ctx = form.get("name", form_ctx)
            payload.field_labels = [f.get("label", "") for f in form.get("fields", [])]
        except HTTPException:
            pass

    labels = ", ".join(payload.field_labels) if payload.field_labels else "name, email, phone"
    prompt = (
        f"You are Novaro copywriter for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\n"
        f"Form: {form_ctx}\nFields: {labels}\nExtra context: {payload.context or 'none'}\n\n"
        "Write concise, conversion-focused copy for Indian SMB leads (WhatsApp follow-up, ₹ budgets).\n"
        "Return JSON only:\n"
        '{"headline":"...","description":"1-2 sentences","fieldPlaceholders":{"name":"...","email":"..."},'
        '"submitButton":"...","consentText":"DPDP-compliant consent under India DPDP Act 2023"}\n'
    )
    try:
        data = await generate_json(prompt, max_tokens=900)
        return FormCopyResponse(
            headline=data.get("headline", "Get in touch"),
            description=data.get("description", ""),
            fieldPlaceholders=data.get("fieldPlaceholders", {}),
            submitButton=data.get("submitButton", "Submit"),
            consentText=data.get("consentText", ""),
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
    client_ctx = ""
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = "Client context unavailable."

    blocks_ctx = payload.block_types or ["hero", "text", "form", "cta"]
    page_name = payload.name or "Landing page"
    if payload.page_id:
        try:
            page = await get_doc_or_404(db.landing_pages, payload.page_id)
            page_name = page.get("name", page_name)
            blocks_ctx = [b.get("type", "text") for b in page.get("blocks", [])]
        except HTTPException:
            pass

    prompt = (
        f"You are Novaro copywriter for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\n"
        f"Landing page: {page_name}\nBlock types: {', '.join(blocks_ctx)}\n"
        f"Context: {payload.context or 'lead generation'}\n\n"
        "Return JSON only with a blocks array. Each block: {type, props}.\n"
        "Types: hero (headline, subheadline, ctaText), text (content markdown), "
        "image (alt, caption), form (headline), cta (headline, buttonText, buttonUrl).\n"
        "Use Indian English, ₹ where relevant, WhatsApp-friendly CTAs.\n"
        '{"blocks":[{"type":"hero","props":{"headline":"...","subheadline":"...","ctaText":"..."}}]}'
    )
    try:
        data = await generate_json(prompt, max_tokens=1500)
        blocks = data.get("blocks", [])
        if not isinstance(blocks, list):
            blocks = []
        return LandingPageCopyResponse(blocks=blocks[:12])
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
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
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
        data = await generate_json(prompt, max_tokens=1200)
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

    client_ctx = ""
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = ""

    prompt = (
        f"You are Novaro email copywriter for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\nGoal: {payload.goal or 'Engage leads'}\nTone: {payload.tone}\n\n"
        "Return JSON with MJML-style blocks for an email builder:\n"
        '{"subject":"...","blocks":[{"id":"b1","type":"header","props":{"text":"..."}},'
        '{"id":"b2","type":"text","props":{"content":"..."}},'
        '{"id":"b3","type":"button","props":{"label":"...","url":"..."}}]}\n'
        "Block types: header, text, button, image, divider. Use {{name}} for personalization.\n"
        "Indian SMB context, WhatsApp-friendly, ₹ where relevant."
    )
    try:
        data = await generate_json(prompt, max_tokens=1500)
        blocks = data.get("blocks", [])
        html = compile_blocks_to_html(blocks) if blocks else ""
        return EmailWriteResponse(
            subject=data.get("subject", "Update from Novaro"),
            blocks=blocks,
            html=html,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/email/subject-lines", response_model=SubjectLinesResponse)
async def subject_line_variants(
    payload: SubjectLinesRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SubjectLinesResponse:
    client_ctx = ""
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = ""

    prompt = (
        f"You are Novaro email strategist.\n\n{client_ctx}\n\n"
        f"Email context: {payload.context or 'Marketing email'}\n"
        f"Current subject: {payload.current_subject or 'none'}\n\n"
        "Write 3 distinct subject line variants optimized for open rate.\n"
        'Return JSON only: {"variants":["line 1","line 2","line 3"]}\n'
        "Keep under 60 chars. Indian English OK. No spammy ALL CAPS."
    )
    try:
        data = await generate_json(prompt, max_tokens=400)
        variants = data.get("variants", [])[:3]
        return SubjectLinesResponse(variants=[str(v) for v in variants])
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
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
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
        data = await generate_json(prompt, max_tokens=400)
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
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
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
        data = await generate_json(prompt, max_tokens=500)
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
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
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
        data = await generate_json(prompt, max_tokens=1800)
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

    client_ctx = ""
    client_oid = None
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
        client_oid = parse_object_id(payload.client_id)
    except HTTPException:
        client_ctx = ""

    start = payload.start_date or date.today().isoformat()
    prompt = (
        f"You are Novaro social media manager for a Gujarat digital marketing agency.\n\n"
        f"{client_ctx}\n\nTheme: {payload.theme or 'General brand awareness'}\n"
        f"Week starting: {start}\n\n"
        "Generate 7 posts (one per day MON-SUN). Return JSON:\n"
        '{"posts":[{"day":"MON","platform":"ig|fb|linkedin|google","content":"...",'
        '"scheduledAt":"09:00","accountPlatforms":["ig","fb"]}]}\n'
        "Captions ready to publish, India-aware, emojis OK, under 280 chars for X-style, "
        "longer for LinkedIn. Include CTA where relevant."
    )
    try:
        data = await generate_json(prompt, max_tokens=2500)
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

    return SocialWeekPostsResponse(posts=items, savedCount=saved)


@router.post("/social/reply-comment", response_model=SocialReplyCommentResponse)
async def reply_to_comment(
    payload: SocialReplyCommentRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialReplyCommentResponse:
    client_ctx = ""
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = ""

    prompt = (
        f"You are Novaro social community manager.\n\n{client_ctx}\n\n"
        f"Platform: {payload.platform}\n"
        f"Post context: {payload.post_context or 'Brand post'}\n"
        f"Comment: {payload.comment_body}\n"
        f"Tone: {payload.tone}\n\n"
        "Write a helpful, on-brand reply (max 280 chars). Return JSON: {\"reply\":\"...\"}\n"
        "Indian English OK. Be warm, not salesy."
    )
    try:
        data = await generate_json(prompt, max_tokens=300)
        return SocialReplyCommentResponse(reply=data.get("reply", "Thanks for your comment!"))
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


async def _studio_prompt(
    db: AsyncIOMotorDatabase, payload: StudioGenerateRequest
) -> str:
    from app.services.brand_context import format_brand_context, get_brand_kit

    client_ctx = ""
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = ""

    kit = await get_brand_kit(db, payload.client_id)
    brand_ctx = format_brand_context(kit)
    tone = payload.tone or (kit or {}).get("voice", "professional, friendly")

    kind = payload.kind.lower()
    if kind == "caption":
        return (
            f"You are Novaro content studio copywriter.\n\n{client_ctx}\n{brand_ctx}\n\n"
            f"Platform: {payload.platform}\nTopic: {payload.topic}\n"
            f"Context: {payload.context}\nTone: {tone}\n\n"
            "Write 3 caption variants. Return JSON: "
            '{"output":"best caption","variants":["v1","v2","v3"]}\n'
            "Use emojis sparingly. India-aware. Under 2200 chars for IG."
        )
    if kind == "ad_copy":
        return (
            f"You are Novaro performance ads copywriter.\n\n{client_ctx}\n{brand_ctx}\n\n"
            f"Product/offer: {payload.topic}\nContext: {payload.context}\nTone: {tone}\n\n"
            "Write Meta/Google ad copy. Return JSON:\n"
            '{"output":"primary text","variants":["headline 1","headline 2","description"]}\n'
            "Include ₹ if relevant. Gujarat SMB audience."
        )
    if kind == "blog_draft":
        return (
            f"You are Novaro content strategist.\n\n{client_ctx}\n{brand_ctx}\n\n"
            f"Topic: {payload.topic}\nBrief: {payload.context}\nTone: {tone}\n\n"
            "Write a blog draft (400-600 words, markdown). Return JSON:\n"
            '{"output":"# Title\\n\\nFull markdown body..."}\n'
            "SEO-friendly H2s. Indian English."
        )
    if kind in ("repurpose", "long_to_short"):
        return (
            f"You are Novaro repurposing editor.\n\n{client_ctx}\n{brand_ctx}\n\n"
            f"Long-form source:\n{payload.long_form or payload.context}\n\n"
            f"Target platform: {payload.platform}\nTone: {tone}\n\n"
            "Repurpose into short-form pieces. Return JSON:\n"
            '{"output":"main short post","variants":["IG caption","LinkedIn post","WhatsApp broadcast"]}\n'
        )
    return (
        f"You are Novaro content studio.\n\n{client_ctx}\n{brand_ctx}\n\n"
        f"Task ({kind}): {payload.topic}\n{payload.context}\n"
        'Return JSON: {"output":"...","variants":[]}'
    )


@router.post("/studio/generate", response_model=StudioGenerateResponse)
async def studio_generate(
    payload: StudioGenerateRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StudioGenerateResponse:
    prompt = await _studio_prompt(db, payload)
    try:
        data = await generate_json(prompt, max_tokens=2500)
        return StudioGenerateResponse(
            kind=payload.kind,
            output=data.get("output", ""),
            variants=[str(v) for v in data.get("variants", [])[:5]],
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


@router.post("/seo/suggest-keywords", response_model=SuggestKeywordsResponse)
async def suggest_keywords(
    payload: SuggestKeywordsRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SuggestKeywordsResponse:
    client_ctx = ""
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = ""

    prompt = (
        f"You are Novaro SEO strategist for Gujarat SMB clients.\n\n{client_ctx}\n\n"
        f"Locale: {payload.locale}\nSeed topic: {payload.seed or 'digital marketing services'}\n\n"
        "Suggest 10 local SEO keywords. Return JSON:\n"
        '{"keywords":[{"keyword":"...","volume":1200,"difficulty":"medium","intent":"commercial"}]}\n'
        "Mix Hindi-English search terms Indians use. Include city names when relevant."
    )
    try:
        data = await generate_json(prompt, max_tokens=1200)
        return SuggestKeywordsResponse(keywords=data.get("keywords", [])[:10])
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/seo/gbp-post", response_model=GbpPostWriteResponse)
async def write_gbp_post(
    payload: GbpPostWriteRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GbpPostWriteResponse:
    from app.services.brand_context import format_brand_context, get_brand_kit

    client_ctx = ""
    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = ""

    kit = await get_brand_kit(db, payload.client_id)
    brand_ctx = format_brand_context(kit)

    prompt = (
        f"You are Novaro local SEO copywriter.\n\n{client_ctx}\n{brand_ctx}\n\n"
        f"Topic: {payload.topic}\nOffer: {payload.offer}\nTone: {payload.tone}\n\n"
        "Write a Google Business Profile post (max 1500 chars). Return JSON:\n"
        '{"summary":"...","callToAction":"LEARN_MORE|BOOK|CALL|ORDER",'
        '"variants":["alt version 1","alt version 2"]}\n'
        "Include local CTA, ₹ if relevant, DPDP-safe language."
    )
    try:
        data = await generate_json(prompt, max_tokens=800)
        return GbpPostWriteResponse(
            summary=data.get("summary", ""),
            callToAction=data.get("callToAction", "LEARN_MORE"),
            variants=[str(v) for v in data.get("variants", [])[:3]],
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
    from app.services.context import format_client_context, get_client_doc

    client_oid = parse_object_id(payload.client_id, "clientId")
    ad_sets = await db.ad_sets.find({"clientId": client_oid}).sort("roas", 1).to_list(50)
    campaigns = {
        str(c["_id"]): c
        for c in await db.ad_campaigns.find({"clientId": client_oid}).to_list(100)
    }

    if not ad_sets:
        return AdsOptimizeResponse(
            summary="No ad sets synced yet. Run ads sync first.",
            proposals=[],
            insightIds=[],
        )

    lines = []
    for s in ad_sets[:12]:
        camp = campaigns.get(str(s.get("adCampaignId")), {})
        lines.append(
            f"- {s.get('name')} | campaign={camp.get('name','?')} | "
            f"spend=₹{s.get('spend',0):,.0f} | ROAS={s.get('roas',0)} | "
            f"CPA=₹{s.get('cpa',0):,.0f} | status={s.get('status')} | id={s['_id']}"
        )

    try:
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
    except HTTPException:
        client_ctx = ""

    prompt = (
        f"You are Novaro paid media optimizer for Indian SMB clients.\n\n{client_ctx}\n\n"
        f"Focus metric: {payload.focus}\n\nAd sets (worst ROAS first):\n"
        + "\n".join(lines)
        + "\n\nIdentify weak ad sets and propose 2-4 specific optimizations. "
        "Return ONLY valid JSON:\n"
        '{"summary":"2 sentences","proposals":[\n'
        '  {"kind":"pause|budget|shift|scale","targetType":"ad_set|campaign",'
        '"targetId":"<mongo id from list>","text":"human readable recommendation",'
        '"payload":{"dailyBudget":1200,"reduceAdSetId":"...","increaseAdSetId":"...",'
        '"increaseDailyBudget":1800}}\n'
        "]}\n"
        "Use exact targetId values from the list. Never propose auto-execution."
    )

    try:
        data = await generate_json(prompt, max_tokens=1500)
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
    )


@router.post("/reports/monthly-summary", response_model=MonthlySummaryResponse)
async def monthly_performance_summary(
    payload: MonthlySummaryRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MonthlySummaryResponse:
    """Summarize this month's performance for client-facing reports."""
    from app.services.attribution import compute_attribution
    from app.services.context import format_client_context, get_client_doc, summarize_client_metrics

    client = await get_client_doc(db, payload.client_id)
    metrics_summary = await summarize_client_metrics(db, payload.client_id, days=30)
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
        f"Client:\n{format_client_context(client)}\n\n"
        f"Metrics (last {payload.range}):\n{metrics_summary}\n\n"
        f"Attribution (linear):\n{attr_lines or 'No attribution data'}\n\n"
        "Return ONLY valid JSON:\n"
        '{"summary":"3-4 sentence executive summary for the client",'
        '"highlights":["win 1","win 2","win 3"],'
        '"recommendations":["next step 1","next step 2"]}\n'
        "Tone: professional, plain English, ₹ for currency, suitable for PDF report cover letter."
    )

    try:
        data = await generate_json(prompt, max_tokens=1200)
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
        client = await get_client_doc(db, payload.client_id)
        client_ctx = format_client_context(client)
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
        data = await generate_json(prompt, max_tokens=400)
        return ReviewReplyDraftResponse(reply=data.get("reply", "Thank you for your feedback!"))
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc

