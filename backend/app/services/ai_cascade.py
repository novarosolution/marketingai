"""Multi-model cascade pipeline — draft+finalize, claude-only, free-only, forced provider."""

from __future__ import annotations

import logging
import time
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai_settings import CascadeMode
from app.services.ai_cache import get_cached_text, set_cached_text
from app.services.ai_providers.base import TextGenerateResult
from app.services.ai_providers.claude import ClaudeProvider
from app.services.ai_providers.registry import (
    TEXT_PROVIDER_CLASSES,
    generate_finalize_text,
    generate_text_with_fallback,
    normalize_provider_order,
)
from app.services.ai_service import AIServiceError, extract_json
from app.services.ai_settings_service import (
    get_team_ai_settings,
    is_near_claude_budget,
    log_model_call,
    resolve_feature_mode,
)
from app.services.ai_task_routing import get_task_routing, provider_display_name

logger = logging.getLogger(__name__)

FINALIZE_RULES = """
You are the final editor. Rewrite the DRAFT into polished output that:
1. Matches the client's brand tone, do-say and don't-say lists exactly.
2. References the client's real services, audience, and USPs — no generic filler.
3. Keeps facts accurate; do not invent offers or prices not in the draft or knowledge base.
4. You PROPOSE content only — never claim messages were sent, posts published, or budget spent.
5. Return ONLY the final output with no meta-commentary about the editing process.
"""

DRAFT_RULES = """
Write a rough first draft. Be concrete but don't worry about perfect polish.
Follow the client knowledge base for services and audience. Output draft content only.
"""


def _build_trace(
    *,
    feature: str,
    mode: str,
    draft: TextGenerateResult | None = None,
    final: TextGenerateResult | None = None,
    latency_ms: int = 0,
    chain: list[dict] | None = None,
    substitutions: list[str] | None = None,
    cached: bool = False,
    recommended: dict | None = None,
    forced_provider: str | None = None,
) -> dict[str, Any]:
    routing = get_task_routing(feature)
    trace: dict[str, Any] = {
        "feature": feature,
        "mode": mode,
        "cached": cached,
        "latencyMs": latency_ms,
        "chain": chain or [],
        "substitutions": substitutions or [],
        "forcedProvider": forced_provider,
        "recommendedLabel": routing.recommended_label,
        "recommendedReason": routing.recommended_reason,
    }
    if draft:
        trace["draftProvider"] = draft.provider
        trace["draftModel"] = draft.model
    if final:
        trace["finalProvider"] = final.provider
        trace["finalModel"] = final.model
    if recommended:
        trace.update(recommended)
    return trace


async def _run_forced_provider(
    provider_id: str,
    prompt: str,
    *,
    system: str,
    max_tokens: int,
) -> TextGenerateResult:
    if provider_id == "claude":
        p = ClaudeProvider()
    else:
        cls = TEXT_PROVIDER_CLASSES.get(provider_id)
        if not cls:
            raise AIServiceError(f"Unknown provider: {provider_id}", status_code=400)
        p = cls()
    if not p.is_available():
        raise AIServiceError(
            f"{provider_display_name(provider_id)} is not available — check API keys",
            status_code=503,
        )
    try:
        return await p.generate_text(prompt, system=system, max_tokens=max_tokens)
    except AIServiceError as exc:
        if provider_id == "bedrock" and exc.status_code == 403:
            claude = ClaudeProvider()
            if claude.is_available():
                return await claude.generate_text(prompt, system=system, max_tokens=max_tokens)
            return await generate_text_with_fallback(
                prompt, system=system, max_tokens=max_tokens,
            )
        if provider_id == "claude" and exc.status_code in (401, 403, 429, 503):
            return await generate_text_with_fallback(
                prompt, system=system, max_tokens=max_tokens,
            )
        raise


async def _draft_with_chain(
    prompt: str,
    *,
    system: str,
    max_tokens: int,
    provider_order: list[str],
) -> tuple[TextGenerateResult, list[dict], list[str]]:
    """Try providers in order; record chain and substitutions."""
    chain: list[dict] = []
    substitutions: list[str] = []
    last_err: Exception | None = None

    for pid in provider_order:
        cls = TEXT_PROVIDER_CLASSES.get(pid)
        if pid == "claude":
            provider = ClaudeProvider()
        elif cls:
            provider = cls()
        else:
            continue
        if not provider.is_available():
            chain.append({"provider": pid, "ok": False, "skipped": True})
            continue
        try:
            result = await provider.generate_text(prompt, system=system, max_tokens=max_tokens)
            chain.append({"provider": pid, "ok": True, "model": result.model})
            if substitutions:
                substitutions.append(f"Used {provider_display_name(pid)} after fallbacks")
            return result, chain, substitutions
        except AIServiceError as exc:
            chain.append({"provider": pid, "ok": False, "error": str(exc)[:120]})
            substitutions.append(f"{provider_display_name(pid)} failed → trying next")
            last_err = exc
        except Exception as exc:
            chain.append({"provider": pid, "ok": False, "error": str(exc)[:120]})
            last_err = exc

    if last_err:
        raise AIServiceError(str(last_err), status_code=502)
    result = await generate_text_with_fallback(
        prompt, system=system, max_tokens=max_tokens, provider_order=provider_order
    )
    return result, chain, substitutions


async def cascade_generate_text(
    db: AsyncIOMotorDatabase | None,
    prompt: str,
    *,
    system: str = "",
    max_tokens: int = 1200,
    feature: str = "generic",
    team_id=None,
    client_id: str | None = None,
    user_id=None,
    forced_provider: str | None = None,
    skip_brain: bool = False,
    force_mode: CascadeMode | None = None,
) -> tuple[str, dict[str, Any]]:
    """
    Run cascade and return (text, trace metadata).
    forced_provider: 'auto' | provider id — user override from model picker.
    skip_brain: internal flag to avoid recursion from Novaro Brain router.
    force_mode: override cascade mode (e.g. free-only for brain web step).
    """
    from app.config import settings as app_settings

    if (
        not skip_brain
        and app_settings.brain_enabled
        and db is not None
        and team_id
        and not (forced_provider and forced_provider != "auto")
    ):
        from app.services.brain.router import brain_wrap_cascade

        return await brain_wrap_cascade(
            db,
            prompt,
            system=system,
            max_tokens=max_tokens,
            feature=feature,
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            forced_provider=forced_provider,
        )

    t0 = time.perf_counter()
    routing = get_task_routing(feature)
    fp = forced_provider if forced_provider and forced_provider != "auto" else None
    prompt_meta: dict[str, Any] = {}

    async def _finish(text: str, trace: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        from app.services.brain.interactions import ensure_trace_interaction

        trace = {**trace, **prompt_meta}
        if db is not None and team_id:
            trace = await ensure_trace_interaction(
                db,
                team_id=team_id,
                feature=feature,
                prompt=prompt,
                response=text,
                trace=trace,
                client_id=client_id,
                user_id=user_id,
            )
        return text, trace

    if db is None or not team_id:
        from app.services.ai_providers.registry import generate_text_claude

        result = await generate_text_claude(prompt, system=system, max_tokens=max_tokens)
        ms = int((time.perf_counter() - t0) * 1000)
        trace = _build_trace(feature=feature, mode="claude-only", final=result, latency_ms=ms)
        return await _finish(result.text, trace)

    settings = await get_team_ai_settings(db, team_id)
    auto_routing = False
    if not fp:
        fp = settings.feature_provider_overrides.get(feature)  # type: ignore[attr-defined]
        if fp == "auto":
            auto_routing = True
            fp = None

    from app.services.ai_prompts import apply_versioned_system

    system, prompt_meta = await apply_versioned_system(
        db, team_id, feature, system, user_id=user_id
    )

    near_budget, budget_pct = await is_near_claude_budget(db, team_id)
    mode: CascadeMode = force_mode or resolve_feature_mode(settings, feature, near_budget=near_budget)
    draft_list = normalize_provider_order(
        list(routing.draft_providers) or list(settings.free_text_provider_order)
    )
    if auto_routing:
        from app.services.brain.interactions import acceptance_rates, reorder_providers_by_acceptance

        rates = await acceptance_rates(db, team_id)
        draft_list = reorder_providers_by_acceptance(draft_list, rates, feature)
    draft_order = draft_list

    # User forced a specific provider — skip cascade modes
    if fp:
        result = await _run_forced_provider(fp, prompt, system=system, max_tokens=max_tokens)
        ms = int((time.perf_counter() - t0) * 1000)
        await log_model_call(
            db, team_id=team_id, client_id=client_id, feature=feature, mode="forced",
            provider=result.provider, model=result.model,
            input_tokens=result.input_tokens, output_tokens=result.output_tokens,
            stage="final", user_id=user_id,
        )
        trace = _build_trace(
            feature=feature, mode="forced", final=result, latency_ms=ms,
            forced_provider=fp,
        )
        trace["budgetUsedPct"] = budget_pct
        return await _finish(result.text, trace)

    trace_base = {"budgetUsedPct": budget_pct}

    cached = get_cached_text(feature, system, prompt, mode)
    if cached:
        ms = int((time.perf_counter() - t0) * 1000)
        trace = _build_trace(feature=feature, mode=mode, latency_ms=ms, cached=True)
        trace["finalProvider"] = "cache"
        trace.update(trace_base)
        return await _finish(cached, trace)

    if mode == "claude-only":
        from app.config import settings as app_settings

        if app_settings.bedrock_prefer_over_claude and app_settings.bedrock_configured():
            result = await generate_text_with_fallback(
                prompt, system=system, max_tokens=max_tokens,
                provider_order=draft_order,
            )
        else:
            claude = ClaudeProvider()
            if claude.is_available():
                try:
                    result = await claude.generate_text(
                        prompt, system=system, max_tokens=max_tokens
                    )
                except AIServiceError as exc:
                    if exc.status_code in (401, 403, 429, 503):
                        result = await generate_text_with_fallback(
                            prompt,
                            system=system,
                            max_tokens=max_tokens,
                            provider_order=draft_order,
                        )
                    else:
                        raise
            else:
                result = await generate_text_with_fallback(
                    prompt, system=system, max_tokens=max_tokens, provider_order=draft_order,
                )
        ms = int((time.perf_counter() - t0) * 1000)
        await log_model_call(
            db, team_id=team_id, client_id=client_id, feature=feature, mode=mode,
            provider=result.provider, model=result.model,
            input_tokens=result.input_tokens, output_tokens=result.output_tokens,
            stage="final", user_id=user_id,
        )
        trace = _build_trace(feature=feature, mode=mode, final=result, latency_ms=ms)
        trace.update(trace_base)
        set_cached_text(feature, system, prompt, mode, result.text)
        return await _finish(result.text, trace)

    if mode == "free-only":
        draft_result, chain, subs = await _draft_with_chain(
            prompt, system=system, max_tokens=max_tokens, provider_order=draft_order,
        )
        ms = int((time.perf_counter() - t0) * 1000)
        await log_model_call(
            db, team_id=team_id, client_id=client_id, feature=feature, mode=mode,
            provider=draft_result.provider, model=draft_result.model,
            input_tokens=draft_result.input_tokens, output_tokens=draft_result.output_tokens,
            stage="final", user_id=user_id,
        )
        trace = _build_trace(
            feature=feature, mode=mode, draft=draft_result, final=draft_result, latency_ms=ms,
            chain=chain, substitutions=subs,
        )
        trace.update(trace_base)
        set_cached_text(feature, system, prompt, mode, draft_result.text)
        return await _finish(draft_result.text, trace)

    # draft+finalize
    draft_result, chain, subs = await _draft_with_chain(
        prompt,
        system=f"{system}\n\n{DRAFT_RULES}".strip(),
        max_tokens=min(max_tokens, 900),
        provider_order=draft_order,
    )
    finalize_prompt = (
        f"DRAFT TO POLISH:\n{draft_result.text}\n\n"
        f"ORIGINAL TASK:\n{prompt}\n\n"
        "Produce the final polished version."
    )
    final_result = await generate_finalize_text(
        finalize_prompt,
        system=f"{system}\n\n{FINALIZE_RULES}".strip(),
        max_tokens=max_tokens,
    )
    ms = int((time.perf_counter() - t0) * 1000)
    await log_model_call(
        db, team_id=team_id, client_id=client_id, feature=feature, mode=mode,
        provider=draft_result.provider, model=draft_result.model,
        input_tokens=draft_result.input_tokens, output_tokens=draft_result.output_tokens,
        stage="draft", user_id=user_id,
    )
    await log_model_call(
        db, team_id=team_id, client_id=client_id, feature=feature, mode=mode,
        provider=final_result.provider, model=final_result.model,
        input_tokens=final_result.input_tokens, output_tokens=final_result.output_tokens,
        stage="finalize", user_id=user_id,
    )
    trace = _build_trace(
        feature=feature, mode=mode, draft=draft_result, final=final_result,
        latency_ms=ms, chain=chain, substitutions=subs,
    )
    trace.update(trace_base)
    set_cached_text(feature, system, prompt, mode, final_result.text)
    return await _finish(final_result.text, trace)


async def cascade_generate_json(
    db: AsyncIOMotorDatabase | None,
    prompt: str,
    *,
    system: str = "",
    max_tokens: int = 1500,
    feature: str = "generic",
    team_id=None,
    client_id: str | None = None,
    user_id=None,
    forced_provider: str | None = None,
) -> tuple[Any, dict[str, Any]]:
    raw, trace = await cascade_generate_text(
        db, prompt, system=system, max_tokens=max_tokens,
        feature=feature, team_id=team_id, client_id=client_id, user_id=user_id,
        forced_provider=forced_provider,
    )
    return extract_json(raw), trace
