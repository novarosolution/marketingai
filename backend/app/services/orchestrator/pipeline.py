"""Central AI orchestration pipeline — recall → understand → gather → compose → verify → learn."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai import ContextRetrievalItem
from app.models.ai_guardrails import GuardrailReport
from app.services.ai_agent import proposals_from_context, run_operations_agent
from app.services.ai_guardrails.runner import run_guardrails_on_output
from app.services.ai_image import generate_client_image
from app.services.ai_output import polish_ai_output
from app.services.ai_service import agent_tools_available
from app.services.brain.admin import feature_allows_brain, resolve_team_threshold
from app.services.brain.router import try_brain_answer
from app.services.brain.web_research import search_web_and_cache
from app.services.orchestrator.classify import IntentKind, classify_intent
from app.services.orchestrator.learn import learn_from_answer
from app.services.orchestrator.trace import build_path_summary, merge_trace, step
from app.services.reasoning.classify import classify_question
from app.services.reasoning.pipeline import (
    ReasoningResult,
    chunk_text_for_stream,
    run_complex_chat,
    run_simple_chat,
)
from app.services.self_knowledge.answers import build_self_knowledge_answer

logger = logging.getLogger(__name__)

StatusCallback = Callable[[str], Awaitable[None] | None]

FEATURE = "chat"


@dataclass
class OrchestratorResult:
    reply: str
    trace: dict[str, Any]
    tools_used: list[str] = field(default_factory=list)
    proposed_actions: list[dict] = field(default_factory=list)
    retrieval_items: list[ContextRetrievalItem] = field(default_factory=list)
    guardrails: GuardrailReport | None = None
    orchestrator_steps: list[dict[str, Any]] = field(default_factory=list)


async def _emit(cb: StatusCallback | None, msg: str) -> None:
    if cb:
        result = cb(msg)
        if result is not None:
            await result


async def _verify_answer(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    feature: str,
    reply: str,
    client_id: str | None,
    context_used,
) -> tuple[str, GuardrailReport | None, dict[str, Any]]:
    report = await run_guardrails_on_output(
        db,
        team_id=team_id,
        feature=feature,
        output_text=reply,
        client_id=client_id,
        context_used=context_used,
    )
    step_info = step(
        "verify",
        status="pass" if report.passed else "warn",
        detail=report.summary,
        issues=len(report.issues),
        checksRun=[c for c in report.checks_run],
    )
    if report.passed or not report.issues:
        return reply, report, step_info

    blocks = [i for i in report.issues if i.severity == "block"]
    if blocks:
        note = "\n\n---\n*Guardrail review: " + "; ".join(i.message[:80] for i in blocks[:2]) + "*"
        return reply + note, report, step_info
    return reply, report, step_info


async def _recall(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    message: str,
    client_id: str | None,
) -> tuple[str | None, dict | None, dict[str, Any]]:
    if not await feature_allows_brain(db, team_id, FEATURE):
        return None, None, step("recall", status="skipped", detail="Brain auto-answer disabled for chat")

    threshold = await resolve_team_threshold(db, team_id)
    hit = await try_brain_answer(
        db,
        team_id=team_id,
        prompt=message,
        feature=FEATURE,
        client_id=client_id,
        user_id=user_id,
        threshold=threshold,
    )
    if hit:
        text, trace = hit
        conf = trace.get("brainConfidence", 0)
        return (
            polish_ai_output(text),
            trace,
            step(
                "recall",
                status="hit",
                detail=f"Brain match {int(conf * 100)}% confidence",
                confidence=conf,
                sources=len(trace.get("brainSources") or []),
            ),
        )
    return None, None, step("recall", status="miss", detail="No confident Brain match")


async def _run_meta(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    message: str,
    client_id: str | None,
) -> OrchestratorResult:
    steps: list[dict] = []
    result = await build_self_knowledge_answer(
        db, user=user, message=message, client_id=client_id
    )
    steps.append(step("understand", intent="meta", detail=result.get("queryKind", "meta")))
    trace = merge_trace(
        {
            "mode": "self-knowledge",
            "finalProvider": "introspection",
            "finalModel": "registry+brain+memory",
            "externalCall": False,
            "feature": FEATURE,
            "queryKind": result.get("queryKind"),
        },
        steps=steps,
        intent="meta",
    )
    steps.append(step("compose", provider="introspection", detail="Meta answer from live registry"))
    steps.append(step("verify", status="pass", detail="Meta answers skip external guardrails"))
    steps.append(step("learn", status="skipped", detail="Meta answers not stored"))
    trace["orchestratorSteps"] = steps
    trace["orchestratorPath"] = build_path_summary(steps)
    return OrchestratorResult(
        reply=polish_ai_output(result["reply"]),
        trace=trace,
        tools_used=result.get("toolsUsed", []),
        orchestrator_steps=steps,
    )


async def _run_image(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    message: str,
    client_id: str | None,
    on_status: StatusCallback | None = None,
) -> OrchestratorResult:
    steps: list[dict] = [step("recall", status="miss", detail="Image requests need generation")]
    steps.append(step("understand", intent="needs_image", detail="Routed to image pipeline"))

    if not client_id:
        reply = "Select a client from the header first — I need brand context to generate an on-brand image."
        steps.append(step("gather", image=False, detail="Client required"))
        trace = merge_trace(
            {"mode": "image", "finalProvider": "none", "externalCall": False, "feature": FEATURE},
            steps=steps,
            intent="needs_image",
        )
        return OrchestratorResult(reply=reply, trace=trace, orchestrator_steps=steps)

    await _emit(on_status, "Generating image…")
    steps.append(step("gather", image=True, detail="Image generation pipeline"))
    try:
        img = await generate_client_image(
            db,
            client_id=client_id,
            brief=message,
            team_id=team_id,
            user_id=user_id,
            width=1024,
            height=1024,
        )
    except Exception as exc:
        logger.warning("Orchestrator image path failed: %s", exc)
        reply = f"I couldn't generate the image right now: {exc}"
        trace = merge_trace(
            {"mode": "image", "finalProvider": "error", "externalCall": True, "feature": FEATURE},
            steps=steps,
            intent="needs_image",
        )
        return OrchestratorResult(reply=reply, trace=trace, orchestrator_steps=steps)

    url = img.get("url") or img.get("thumbnailUrl", "")
    caption = img.get("caption") or "Generated image"
    provider = img.get("imageProvider") or "image"
    reply = f"**{caption}**\n\n![Generated image]({url})\n\n*Provider: {provider} · Asset saved to library*"
    img_trace = img.get("trace") or {}
    steps.append(
        step(
            "compose",
            provider=provider,
            finalProvider=provider,
            detail="Image rendered + captioned",
        )
    )
    trace = merge_trace(
        {
            **img_trace,
            "mode": "image",
            "finalProvider": provider,
            "finalModel": img_trace.get("finalModel", "image"),
            "externalCall": True,
            "feature": "image_gen",
            "assetId": img.get("assetId"),
        },
        steps=steps,
        intent="needs_image",
    )
    steps.append(step("verify", status="pass", detail="Image path — text guardrails skipped"))
    learned = await learn_from_answer(
        db,
        team_id=team_id,
        user_id=user_id,
        client_id=client_id,
        feature=FEATURE,
        prompt=message,
        response=f"{caption}\n{url}",
        trace=trace,
        route="image",
    )
    steps.append(
        step(
            "learn",
            status="stored" if learned.get("brainStored") else "skipped",
            stored=bool(learned.get("brainStored")),
            knowledgeId=learned.get("brainKnowledgeId"),
        )
    )
    trace = learned
    trace["orchestratorSteps"] = steps
    trace["orchestratorPath"] = build_path_summary(steps)
    return OrchestratorResult(
        reply=polish_ai_output(reply),
        trace=trace,
        tools_used=["generate_image"],
        orchestrator_steps=steps,
    )


async def _run_tools(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    message: str,
    client_id: str | None,
    history: list[dict],
    system: str,
    on_status: StatusCallback | None = None,
) -> OrchestratorResult | None:
    if not agent_tools_available():
        return None

    claude_messages = [
        {"role": m["role"], "content": m["content"]}
        for m in history
        if m.get("role") in ("user", "assistant")
    ]

    await _emit(on_status, "Calling tools (CRM, analytics…)…")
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
    steps = [
        step("recall", status="miss"),
        step("understand", intent="needs_data", detail="Live data via tools"),
        step("gather", tools=result.tools_used, detail=f"{len(result.tools_used)} tool(s) invoked"),
        step(
            "compose",
            provider=result.provider,
            finalProvider=result.provider,
            detail="Agent composed answer from tool results",
        ),
    ]
    trace = merge_trace(
        {
            "mode": "agent-tools",
            "finalProvider": result.provider,
            "finalModel": "tool-use",
            "externalCall": True,
            "feature": FEATURE,
        },
        steps=steps,
        intent="needs_data",
    )
    reply = polish_ai_output(result.reply)
    reply, report, verify_step = await _verify_answer(
        db, team_id=user["teamId"], feature=FEATURE, reply=reply, client_id=client_id, context_used=None
    )
    steps.append(verify_step)
    learned = await learn_from_answer(
        db,
        team_id=user["teamId"],
        user_id=user["_id"],
        client_id=client_id,
        feature=FEATURE,
        prompt=message,
        response=reply,
        trace=trace,
        route="tools",
    )
    steps.append(
        step(
            "learn",
            status="stored" if learned.get("brainStored") else "skipped",
            stored=bool(learned.get("brainStored")),
            knowledgeId=learned.get("brainKnowledgeId"),
        )
    )
    trace = learned
    trace["guardrailsPassed"] = report.passed if report else True
    trace["orchestratorSteps"] = steps
    trace["orchestratorPath"] = build_path_summary(steps)
    return OrchestratorResult(
        reply=reply,
        trace=trace,
        tools_used=result.tools_used,
        proposed_actions=proposed,
        guardrails=report,
        orchestrator_steps=steps,
    )


async def _run_reason_compose(
    db: AsyncIOMotorDatabase,
    *,
    message: str,
    system: str,
    team_id,
    user_id,
    client_id: str | None,
    intent: IntentKind,
    forced_provider: str | None,
    on_status: StatusCallback | None = None,
) -> tuple[ReasoningResult, list[dict], str | None]:
    """GATHER + REASON + COMPOSE. Routes simple → fast path, complex → plan + verify."""
    steps: list[dict] = []
    web_ctx: str | None = None
    complexity = classify_question(message)
    cited = None

    if intent == "needs_fresh_info":
        await _emit(on_status, "Researching the web with cited sources…")
        from app.services.brain.web_research_engine import run_cited_web_answer

        cited = await run_cited_web_answer(
            db,
            team_id=team_id,
            user_id=user_id,
            query=message,
            client_id=client_id,
            system=system,
            force_refresh=True,
        )
        steps.append(
            step(
                "gather",
                web=True,
                detail=f"{len(cited.sources)} source(s) · {len(cited.queries_run)} queries"
                + (" · from Brain cache" if cited.from_cache else ""),
                sources=len(cited.sources),
                cached=cited.from_cache,
            )
        )
        if (cited.sources or cited.from_cache) and complexity == "simple":
            steps.append(
                step(
                    "compose",
                    finalProvider=cited.trace.get("finalProvider", "cascade"),
                    draftProvider=cited.trace.get("draftProvider"),
                    provider=cited.trace.get("finalProvider"),
                    detail="Web research synthesis (quick)",
                    reasoned=False,
                )
            )
            rr = ReasoningResult(
                reply=cited.answer_markdown,
                trace={
                    **cited.trace,
                    "webSources": cited.sources,
                    "webQueriesRun": cited.queries_run,
                    "intent": intent,
                    "complexity": "simple",
                    "reasoningPath": "web-cited",
                    "orchestratorWeb": True,
                },
                reasoning_path="web-cited",
            )
            return rr, steps, cited.answer_markdown

        if cited.sources or cited.from_cache:
            web_ctx = cited.answer_markdown
        else:
            web_ctx = await search_web_and_cache(db, team_id=team_id, query=message)
            steps[-1] = step(
                "gather",
                web=bool(web_ctx),
                detail="Fallback web snippets" if web_ctx else "No web results",
            )
    else:
        steps.append(
            step(
                "gather",
                web=False,
                detail="Brain + memory (deep reasoning)" if complexity == "complex" else "Brain + memory only",
            )
        )

    enriched_system = system
    if web_ctx:
        enriched_system = f"{system}\n\n--- WEB RESEARCH (cite when used) ---\n{web_ctx}".strip()

    steps.append(
        step(
            "understand",
            intent=intent,
            complexity=complexity,
            detail="Internal plan → verify" if complexity == "complex" else "Direct compose",
        )
    )

    if complexity == "complex":
        await _emit(on_status, "Planning and reasoning…")
        rr = await run_complex_chat(
            db,
            message=message,
            system=enriched_system,
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            forced_provider=forced_provider,
            on_status=on_status,
        )
        flags = rr.self_check_flags or []
        steps.append(
            step(
                "verify",
                status="warn" if flags else "pass",
                detail=(
                    f"{len(flags)} unverified claim(s)"
                    if flags
                    else "Claims checked against retrieved sources"
                ),
            )
        )
    else:
        await _emit(on_status, "Quick answer…")
        rr = await run_simple_chat(
            db,
            message=message,
            system=enriched_system,
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            forced_provider=forced_provider,
        )
        if web_ctx and rr.trace:
            rr.trace["webResearchUsed"] = True

    if cited and complexity == "complex":
        rr.trace["webSources"] = cited.sources
        rr.trace["webQueriesRun"] = cited.queries_run
        rr.trace["orchestratorWeb"] = True

    draft = rr.trace.get("draftProvider")
    final = rr.trace.get("finalProvider")
    steps.append(
        step(
            "compose",
            draftProvider=draft,
            finalProvider=final,
            provider=final,
            detail=rr.trace.get("mode", "cascade"),
            reasoned=complexity == "complex",
        )
    )
    return rr, steps, web_ctx


async def run_orchestrator(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    message: str,
    system: str,
    client_id: str | None,
    history: list[dict] | None = None,
    forced_provider: str | None = None,
    context_used=None,
    on_status: StatusCallback | None = None,
) -> OrchestratorResult:
    """Execute full orchestration pipeline for one chat turn."""
    team_id = user["teamId"]
    user_id = user["_id"]
    steps: list[dict] = []

    # 1. RECALL
    await _emit(on_status, "Checking Novaro Brain and memory…")
    recalled, recall_trace, recall_step = await _recall(
        db, team_id=team_id, user_id=user_id, message=message, client_id=client_id
    )
    steps.append(recall_step)
    if recalled and recall_trace:
        recall_trace = merge_trace(recall_trace, steps=steps, intent="recall")
        recall_trace["orchestratorPath"] = build_path_summary(steps)
        steps.append(step("verify", status="pass", detail="Recalled answer — guardrails skipped"))
        steps.append(step("learn", status="skipped", detail="Already in Brain"))
        recall_trace["orchestratorSteps"] = steps
        return OrchestratorResult(
            reply=recalled,
            trace=recall_trace,
            orchestrator_steps=steps,
        )

    # 2. UNDERSTAND
    intent = classify_intent(message, history_len=len(history or []))
    await _emit(on_status, f"Understanding question ({intent})…")

    if intent == "meta":
        meta = await _run_meta(db, user=user, message=message, client_id=client_id)
        meta.orchestrator_steps = [recall_step, *meta.orchestrator_steps]
        meta.trace["orchestratorSteps"] = meta.orchestrator_steps
        meta.trace["orchestratorPath"] = build_path_summary(meta.orchestrator_steps)
        return meta

    if intent == "needs_image":
        img = await _run_image(
            db,
            team_id=team_id,
            user_id=user_id,
            message=message,
            client_id=client_id,
            on_status=on_status,
        )
        img.orchestrator_steps = [recall_step, *img.orchestrator_steps]
        img.trace["orchestratorSteps"] = img.orchestrator_steps
        img.trace["orchestratorPath"] = build_path_summary(img.orchestrator_steps)
        return img

    if intent == "needs_data":
        tool_result = await _run_tools(
            db,
            user=user,
            message=message,
            client_id=client_id,
            history=history or [],
            system=system,
            on_status=on_status,
        )
        if tool_result:
            tool_result.orchestrator_steps = [recall_step, *tool_result.orchestrator_steps]
            tool_result.trace["orchestratorSteps"] = tool_result.orchestrator_steps
            tool_result.trace["orchestratorPath"] = build_path_summary(tool_result.orchestrator_steps)
            return tool_result

    # 3–4. GATHER + REASON + COMPOSE
    rr, compose_steps, _web = await _run_reason_compose(
        db,
        message=message,
        system=system,
        team_id=team_id,
        user_id=user_id,
        client_id=client_id,
        intent=intent,
        forced_provider=forced_provider,
        on_status=on_status,
    )
    steps.extend(compose_steps)

    reply = polish_ai_output(rr.reply)
    trace = {**rr.trace, "intent": intent}

    # 5. VERIFY
    await _emit(on_status, "Running quality guardrails…")
    reply, report, verify_step = await _verify_answer(
        db,
        team_id=team_id,
        feature=FEATURE,
        reply=reply,
        client_id=client_id,
        context_used=context_used,
    )
    steps.append(verify_step)
    trace["guardrailsPassed"] = report.passed if report else True

    # 6. LEARN
    learned = await learn_from_answer(
        db,
        team_id=team_id,
        user_id=user_id,
        client_id=client_id,
        feature=FEATURE,
        prompt=message,
        response=reply,
        trace=trace,
        route="orchestrator",
        skip=not trace.get("externalCall"),
    )
    steps.append(
        step(
            "learn",
            status="stored" if learned.get("brainStored") else "skipped",
            stored=bool(learned.get("brainStored")),
            knowledgeId=learned.get("brainKnowledgeId"),
        )
    )

    full_steps = [recall_step, *steps]
    trace = merge_trace(learned, steps=full_steps, intent=intent)
    return OrchestratorResult(
        reply=reply,
        trace=trace,
        tools_used=rr.tools_used,
        guardrails=report,
        orchestrator_steps=full_steps,
    )


async def stream_orchestrator(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    message: str,
    system: str,
    client_id: str | None,
    history: list[dict] | None = None,
    forced_provider: str | None = None,
    context_used=None,
) -> AsyncIterator[dict[str, Any]]:
    """Yield {status}, {aiTrace}, {text} chunks, then {result: OrchestratorResult}."""
    status_queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    async def on_status(msg: str) -> None:
        await status_queue.put({"status": msg})

    async def run() -> OrchestratorResult:
        return await run_orchestrator(
            db,
            user=user,
            message=message,
            system=system,
            client_id=client_id,
            history=history,
            forced_provider=forced_provider,
            context_used=context_used,
            on_status=on_status,
        )

    task = asyncio.create_task(run())
    while not task.done() or not status_queue.empty():
        try:
            event = status_queue.get_nowait()
            yield event
        except asyncio.QueueEmpty:
            if task.done():
                break
            await asyncio.sleep(0.05)

    result = await task

    yield {"aiTrace": result.trace}

    for chunk in chunk_text_for_stream(result.reply):
        yield {"text": chunk}

    yield {"result": result}
