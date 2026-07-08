"""Novaro Brain routing — stored knowledge → web+free → premium cascade."""

from __future__ import annotations

import logging
import time
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.services.brain.admin import feature_allows_brain, resolve_team_threshold
from app.services.brain.interactions import log_interaction
from app.services.brain.knowledge import record_brain_reuse, seed_marketing_knowledge, store_knowledge
from app.services.brain.search import DEFAULT_CONFIDENCE_THRESHOLD, best_brain_match
from app.services.brain.web_research import search_web_and_cache

logger = logging.getLogger(__name__)

HIGH_STAKES_FEATURES = frozenset(
    {
        "strategy",
        "strategy_adapt",
        "deals_at_risk",
        "ads_optimize",
        "analyze",
        "campaign_brief",
        "chat",
        "assistant_command",
        "workflow_build",
        "briefing",
        "data_query",
    }
)


def _brain_trace(
    *,
    feature: str,
    answer: str,
    confidence: float,
    sources: list[dict],
    latency_ms: int,
    interaction_id: str,
    knowledge_id: str | None = None,
) -> dict[str, Any]:
    return {
        "mode": "brain",
        "finalProvider": "novaro_brain",
        "finalModel": "Novaro Brain",
        "brainConfidence": confidence,
        "brainSources": sources,
        "brainInteractionId": interaction_id,
        "brainKnowledgeId": knowledge_id,
        "latencyMs": latency_ms,
        "externalCall": False,
        "feature": feature,
        "recommendedLabel": "Novaro Brain",
        "recommendedReason": "Answered from stored knowledge — no external AI call",
    }


async def try_brain_answer(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    prompt: str,
    feature: str,
    client_id: str | None = None,
    user_id=None,
    threshold: float | None = None,
) -> tuple[str, dict[str, Any]] | None:
    """Step 1: return answer if brain is confident, else None."""
    if not settings.brain_enabled:
        return None

    await seed_marketing_knowledge(db, team_id)
    if not await feature_allows_brain(db, team_id, feature):
        return None
    conf = threshold or await resolve_team_threshold(db, team_id) or settings.brain_confidence_threshold or DEFAULT_CONFIDENCE_THRESHOLD
    match = await best_brain_match(
        db,
        team_id=team_id,
        query=prompt,
        client_id=client_id,
        task_type=feature,
        threshold=conf,
    )
    if not match:
        return None

    t0 = time.perf_counter()
    await record_brain_reuse(db, match.entry_id)
    sources = [
        {
            "entryId": match.entry_id,
            "type": match.kind,
            "title": (match.sources[0].get("title") if match.sources else None)
            or (match.question or "")[:120],
            "date": (match.sources[0].get("date") if match.sources else None) or "",
            "documentId": (match.sources[0].get("documentId") if match.sources else None) or "",
        },
        *match.sources,
    ]
    ms = int((time.perf_counter() - t0) * 1000)
    interaction_id = await log_interaction(
        db,
        team_id=team_id,
        feature=feature,
        prompt=prompt,
        response=match.answer,
        route="brain",
        provider="novaro_brain",
        model="Novaro Brain",
        mode="brain",
        latency_ms=ms,
        client_id=client_id,
        user_id=user_id,
        brain_confidence=match.score,
        brain_sources=sources,
        knowledge_id=match.entry_id,
        external_call=False,
    )
    trace = _brain_trace(
        feature=feature,
        answer=match.answer,
        confidence=match.score,
        sources=sources,
        latency_ms=ms,
        interaction_id=interaction_id,
        knowledge_id=match.entry_id,
    )
    return match.answer, trace


async def brain_wrap_cascade(
    db: AsyncIOMotorDatabase,
    prompt: str,
    *,
    system: str = "",
    max_tokens: int = 1200,
    feature: str = "generic",
    team_id=None,
    client_id: str | None = None,
    user_id=None,
    forced_provider: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """
    Full Novaro Brain pipeline:
    1) stored knowledge  2) web+free  3) premium cascade  4) store result
    """
    from app.services.ai_cascade import cascade_generate_text

    # Forced provider = user override — skip brain retrieval, still log/store
    if forced_provider and forced_provider != "auto":
        text, trace = await cascade_generate_text(
            db,
            prompt,
            system=system,
            max_tokens=max_tokens,
            feature=feature,
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            forced_provider=forced_provider,
            skip_brain=True,
        )
        kid = await _store_and_log(
            db,
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            feature=feature,
            prompt=prompt,
            response=text,
            route="premium",
            trace=trace,
        )
        trace["brainKnowledgeId"] = kid
        return text, trace

    hit = await try_brain_answer(
        db,
        team_id=team_id,
        prompt=prompt,
        feature=feature,
        client_id=client_id,
        user_id=user_id,
    )
    if hit:
        return hit

    t0 = time.perf_counter()
    enriched_system = system
    web_ctx = ""
    route = "premium"

    from app.services.brain.rag import build_rag_context

    rag_ctx, rag_sources = await build_rag_context(
        db,
        team_id=team_id,
        query=prompt,
        client_id=client_id,
        task_type=feature,
    )
    if rag_ctx:
        enriched_system = f"{enriched_system}\n\n{rag_ctx}".strip()

    # Step 2: web research + free models for non-high-stakes
    if feature not in HIGH_STAKES_FEATURES:
        web_ctx = await search_web_and_cache(db, team_id=team_id, query=prompt)
        if web_ctx:
            enriched_system = f"{system}\n\n{web_ctx}".strip()
            route = "web_free"

    # Step 3: escalate — high-stakes uses team cascade; others try free-first
    cascade_kwargs: dict[str, Any] = dict(
        system=enriched_system,
        max_tokens=max_tokens,
        feature=feature,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        skip_brain=True,
    )
    if feature not in HIGH_STAKES_FEATURES and not web_ctx:
        cascade_kwargs["force_mode"] = "free-only"

    text, trace = await cascade_generate_text(db, prompt, **cascade_kwargs)
    ms = int((time.perf_counter() - t0) * 1000)
    trace["latencyMs"] = trace.get("latencyMs", 0) + ms
    trace["brainRoute"] = route
    trace["webResearchUsed"] = bool(web_ctx)
    trace["externalCall"] = True
    if rag_sources:
        trace["brainSources"] = rag_sources
        trace["ragUsed"] = True

    kid = await _store_and_log(
        db,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        feature=feature,
        prompt=prompt,
        response=text,
        route=route,
        trace=trace,
        web_sources=[{"type": "web", "title": "Web research"}] if web_ctx else [],
    )
    trace["brainKnowledgeId"] = kid
    trace["brainStored"] = True
    return text, trace


async def persist_escalated_answer(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    client_id: str | None,
    user_id,
    feature: str,
    prompt: str,
    response: str,
    trace: dict,
    route: str = "premium",
) -> dict:
    """Step 4 for endpoints that handle their own provider call (e.g. chat stream)."""
    kid = await _store_and_log(
        db,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        feature=feature,
        prompt=prompt,
        response=response,
        route=route,
        trace=trace,
    )
    trace = {**trace, "brainKnowledgeId": kid, "brainStored": True}
    return trace


async def _store_and_log(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    client_id: str | None,
    user_id,
    feature: str,
    prompt: str,
    response: str,
    route: str,
    trace: dict,
    web_sources: list[dict] | None = None,
) -> str:
    sources = list(trace.get("brainSources") or []) + (web_sources or [])
    kid = await store_knowledge(
        db,
        team_id=team_id,
        client_id=client_id,
        question=prompt,
        answer=response,
        kind="qa",
        task_type=feature,
        quality="pending",
        sources=sources,
        source_provider=trace.get("finalProvider", ""),
        source_model=trace.get("finalModel", ""),
        source_mode=trace.get("mode", ""),
    )
    await log_interaction(
        db,
        team_id=team_id,
        feature=feature,
        prompt=prompt,
        response=response,
        route=route,
        provider=trace.get("finalProvider", "unknown"),
        model=trace.get("finalModel", ""),
        mode=trace.get("mode", ""),
        latency_ms=int(trace.get("latencyMs", 0)),
        client_id=client_id,
        user_id=user_id,
        brain_sources=sources,
        knowledge_id=kid,
        external_call=True,
    )
    return kid
