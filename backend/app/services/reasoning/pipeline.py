"""Deep reasoning pipeline — plan internally, answer cleanly, self-check claims."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.ai_cascade import cascade_generate_json, cascade_generate_text
from app.services.brain.router import try_brain_answer
from app.services.context_retrieval.assembler import assemble_legacy_style
from app.services.reasoning.classify import classify_question
from app.services.reasoning.clean import clean_final_answer
from app.services.reasoning.verify import heuristic_unsupported_claims

logger = logging.getLogger(__name__)

REASONING_SYS = """You are Novaro Strategist. Use ONLY the evidence and internal plan provided.

OUTPUT RULES (critical):
- Write a clean, concise FINAL answer only — never show your plan, steps, or scratch work.
- Do NOT use labels like "Step 1", "First I will", "Internal plan", or "Let me think".
- Use short headings and bullets when helpful for multi-part answers.
- Cite numbers ONLY if they appear in the evidence; otherwise say data is unavailable.
- Acknowledge data gaps briefly without apologizing excessively."""

PLAN_SYS = """You are an internal planning module. Output ONLY valid JSON — never user-facing prose.
The user will NEVER see this output."""

SELF_CHECK_SYS = """You verify AI answers against evidence. Output ONLY valid JSON. Be strict.
Remove or qualify any claim not directly supported by the evidence."""


@dataclass
class ReasoningResult:
    reply: str
    trace: dict[str, Any]
    tools_used: list[str] = field(default_factory=list)
    self_check_flags: list[str] = field(default_factory=list)
    reasoning_path: str = "simple"


StatusCallback = Callable[[str], Awaitable[None] | None]


async def _emit(cb: StatusCallback | None, msg: str) -> None:
    if cb:
        result = cb(msg)
        if result is not None:
            await result


async def _gather_evidence(
    db: AsyncIOMotorDatabase,
    *,
    message: str,
    team_id,
    user_id,
    client_id: str | None,
) -> tuple[str, list[dict], list[str]]:
    """Ranked Brain + memory + client activity — deduped, budget-fit."""
    return await assemble_legacy_style(
        db,
        query=message,
        team_id=team_id,
        user_id=user_id,
        client_id=client_id,
    )


async def _internal_plan(
    db: AsyncIOMotorDatabase,
    *,
    message: str,
    evidence: str,
    team_id,
    client_id: str | None,
    user_id,
) -> dict[str, Any]:
    prompt = f"""User question:
{message}

Available evidence (may be partial):
{evidence[:6000] or "No retrieved evidence — note gaps in plan."}

Return JSON:
{{
  "steps": [
    {{"step": 1, "action": "what to determine", "source": "memory|brain|metrics|general"}}
  ],
  "keyPointsToAddress": ["..."],
  "dataGaps": ["anything not in evidence"]
}}"""
    try:
        data, _ = await cascade_generate_json(
            db,
            prompt,
            system=PLAN_SYS,
            max_tokens=800,
            feature="chat",
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
        )
        if isinstance(data, dict):
            return data
    except Exception as exc:
        logger.warning("Internal plan failed: %s", exc)
    return {"steps": [{"step": 1, "action": "Answer directly from evidence", "source": "general"}], "keyPointsToAddress": [message[:200]], "dataGaps": []}


async def _self_check(
    db: AsyncIOMotorDatabase,
    *,
    answer: str,
    evidence: str,
    sources: list[dict],
    team_id,
    client_id: str | None,
    user_id,
) -> dict[str, Any]:
    src_summary = json.dumps(sources[:12], default=str)[:3000]
    prompt = f"""EVIDENCE:
{evidence[:5000]}

SOURCE INDEX:
{src_summary}

ANSWER TO VERIFY:
{answer}

Return JSON:
{{
  "supportedClaims": ["short claim strings that ARE backed by evidence"],
  "unsupportedClaims": ["claim strings NOT backed by evidence — be strict"],
  "needsRevision": false,
  "revisedAnswer": ""
}}
If unsupportedClaims is non-empty, set needsRevision true and provide revisedAnswer that removes or qualifies unsupported claims."""
    try:
        data, trace = await cascade_generate_json(
            db,
            prompt,
            system=SELF_CHECK_SYS,
            max_tokens=1200,
            feature="chat",
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
        )
        if isinstance(data, dict):
            data["_checkTrace"] = trace
            return data
    except Exception as exc:
        logger.warning("Self-check failed: %s", exc)
    return {"supportedClaims": [], "unsupportedClaims": [], "needsRevision": False, "revisedAnswer": ""}


def _append_verification_note(answer: str, unsupported: list[str]) -> str:
    if not unsupported:
        return answer
    items = "; ".join(unsupported[:3])
    note = f"\n\n---\n*Verification: I could not fully verify: {items}. Treat as estimate or confirm in dashboard.*"
    return answer + note


async def run_simple_chat(
    db: AsyncIOMotorDatabase,
    *,
    message: str,
    system: str,
    team_id,
    client_id: str | None,
    user_id,
    forced_provider: str | None = None,
) -> ReasoningResult:
    """Fast path — Brain hit or standard cascade."""
    hit = await try_brain_answer(
        db,
        team_id=team_id,
        prompt=message,
        feature="chat",
        client_id=client_id,
        user_id=user_id,
    )
    if hit:
        text, trace = hit
        trace["reasoningPath"] = "simple"
        trace["complexity"] = "simple"
        from app.services.ai_output import polish_ai_output

        return ReasoningResult(reply=polish_ai_output(text), trace=trace, reasoning_path="simple")

    from app.services.brain.router import brain_wrap_cascade

    text, trace = await brain_wrap_cascade(
        db,
        message,
        system=system,
        max_tokens=1200,
        feature="chat",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        forced_provider=forced_provider,
    )
    trace["reasoningPath"] = "simple"
    trace["complexity"] = "simple"
    from app.services.ai_output import polish_ai_output

    return ReasoningResult(reply=polish_ai_output(text), trace=trace, reasoning_path="simple")


async def run_complex_chat(
    db: AsyncIOMotorDatabase,
    *,
    message: str,
    system: str,
    team_id,
    client_id: str | None,
    user_id,
    forced_provider: str | None = None,
    on_status: StatusCallback | None = None,
) -> ReasoningResult:
    """Deep path — gather → plan (internal) → answer → self-check."""
    await _emit(on_status, "Gathering context from Brain and memory…")
    evidence, sources, tools = await _gather_evidence(
        db, message=message, team_id=team_id, user_id=user_id, client_id=client_id
    )

    await _emit(on_status, "Planning approach…")
    plan = await _internal_plan(
        db, message=message, evidence=evidence, team_id=team_id, client_id=client_id, user_id=user_id
    )

    plan_json = json.dumps(plan, default=str)[:2500]
    enriched = f"""{system}

INTERNAL PLAN (do not repeat to user):
{plan_json}

EVIDENCE:
{evidence or "No retrieved evidence — state limitations clearly."}

Address: {json.dumps(plan.get("keyPointsToAddress", []))}
Data gaps to acknowledge: {json.dumps(plan.get("dataGaps", []))}"""

    await _emit(on_status, "Reasoning through your question…")
    answer, gen_trace = await cascade_generate_text(
        db,
        message,
        system=f"{REASONING_SYS}\n\n{enriched}",
        max_tokens=1400,
        feature="chat",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        forced_provider=forced_provider,
        skip_brain=True,
    )

    await _emit(on_status, "Verifying claims against sources…")
    check = await _self_check(
        db,
        answer=answer,
        evidence=evidence,
        sources=sources,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )

    unsupported = [str(c) for c in (check.get("unsupportedClaims") or []) if c]
    if not unsupported:
        unsupported = heuristic_unsupported_claims(answer, evidence)

    final = clean_final_answer(answer)
    if check.get("needsRevision") and check.get("revisedAnswer"):
        final = clean_final_answer(str(check["revisedAnswer"]).strip() or answer)
    elif unsupported and not check.get("needsRevision"):
        final = _append_verification_note(final, unsupported)

    trace = {
        **gen_trace,
        "reasoningPath": "complex",
        "complexity": "complex",
        "reasoningPlan": plan,
        "planStepCount": len(plan.get("steps") or []),
        "selfCheck": {
            "supported": check.get("supportedClaims") or [],
            "unsupported": unsupported,
        },
        "selfCheckFlags": unsupported,
        "sourcesUsed": sources[:10],
        "externalCall": True,
        "feature": "chat",
    }
    from app.services.ai_output import polish_ai_output

    final = polish_ai_output(final)
    return ReasoningResult(
        reply=final,
        trace=trace,
        tools_used=tools,
        self_check_flags=unsupported,
        reasoning_path="complex",
    )


async def run_chat_with_reasoning(
    db: AsyncIOMotorDatabase,
    *,
    message: str,
    system: str,
    team_id,
    client_id: str | None,
    user_id,
    forced_provider: str | None = None,
    on_status: StatusCallback | None = None,
) -> ReasoningResult:
    complexity = classify_question(message)
    if complexity == "simple":
        await _emit(on_status, "Quick answer…")
        return await run_simple_chat(
            db,
            message=message,
            system=system,
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            forced_provider=forced_provider,
        )
    return await run_complex_chat(
        db,
        message=message,
        system=system,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        forced_provider=forced_provider,
        on_status=on_status,
    )


def chunk_text_for_stream(text: str, words_per_chunk: int = 6) -> list[str]:
    """Simulate streaming for non-streaming model output."""
    words = text.split()
    chunks: list[str] = []
    buf: list[str] = []
    for w in words:
        buf.append(w)
        if len(buf) >= words_per_chunk:
            chunks.append(" ".join(buf) + " ")
            buf = []
    if buf:
        chunks.append(" ".join(buf))
    return chunks if chunks else [text]


async def stream_chat_with_reasoning(
    db: AsyncIOMotorDatabase,
    *,
    message: str,
    system: str,
    team_id,
    client_id: str | None,
    user_id,
    forced_provider: str | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Yield {status}, {text}, then {result: ReasoningResult}."""
    complexity = classify_question(message)
    if complexity == "simple":
        yield {"status": "Quick answer…"}
        result = await run_simple_chat(
            db,
            message=message,
            system=system,
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            forced_provider=forced_provider,
        )
        for chunk in chunk_text_for_stream(result.reply):
            yield {"text": chunk}
        yield {"result": result}
        return

    yield {"status": "Gathering context from Brain and memory…"}
    evidence, sources, tools = await _gather_evidence(
        db, message=message, team_id=team_id, user_id=user_id, client_id=client_id
    )

    yield {"status": "Planning approach…"}
    plan = await _internal_plan(
        db, message=message, evidence=evidence, team_id=team_id, client_id=client_id, user_id=user_id
    )

    plan_json = json.dumps(plan, default=str)[:2500]
    enriched = f"""{system}

INTERNAL PLAN (do not repeat to user):
{plan_json}

EVIDENCE:
{evidence or "No retrieved evidence — state limitations clearly."}

Address: {json.dumps(plan.get("keyPointsToAddress", []))}
Data gaps to acknowledge: {json.dumps(plan.get("dataGaps", []))}"""

    yield {"status": "Reasoning through your question…"}
    answer, gen_trace = await cascade_generate_text(
        db,
        message,
        system=f"{REASONING_SYS}\n\n{enriched}",
        max_tokens=1400,
        feature="chat",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        forced_provider=forced_provider,
        skip_brain=True,
    )

    yield {"status": "Verifying claims against sources…"}
    check = await _self_check(
        db,
        answer=answer,
        evidence=evidence,
        sources=sources,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )

    unsupported = [str(c) for c in (check.get("unsupportedClaims") or []) if c]
    if not unsupported:
        unsupported = heuristic_unsupported_claims(answer, evidence)

    final = clean_final_answer(answer)
    if check.get("needsRevision") and check.get("revisedAnswer"):
        final = clean_final_answer(str(check["revisedAnswer"]).strip() or answer)
    elif unsupported and not check.get("needsRevision"):
        final = _append_verification_note(final, unsupported)

    trace = {
        **gen_trace,
        "reasoningPath": "complex",
        "complexity": "complex",
        "reasoningPlan": plan,
        "planStepCount": len(plan.get("steps") or []),
        "selfCheck": {
            "supported": check.get("supportedClaims") or [],
            "unsupported": unsupported,
        },
        "selfCheckFlags": unsupported,
        "sourcesUsed": sources[:10],
        "externalCall": True,
        "feature": "chat",
    }
    from app.services.ai_output import polish_ai_output

    result = ReasoningResult(
        reply=polish_ai_output(final),
        trace=trace,
        tools_used=tools,
        self_check_flags=unsupported,
        reasoning_path="complex",
    )
    for chunk in chunk_text_for_stream(result.reply):
        yield {"text": chunk}
    yield {"result": result}
