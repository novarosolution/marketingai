"""Multi-model cascade pipeline — draft+finalize, claude-only, free-only."""

from __future__ import annotations

import logging
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai_settings import CascadeMode
from app.services.ai_cache import get_cached_text, set_cached_text
from app.services.ai_providers.claude import ClaudeProvider
from app.services.ai_providers.registry import (
    generate_finalize_text,
    generate_text_with_fallback,
)
from app.services.ai_service import AIServiceError, extract_json
from app.services.ai_settings_service import (
    get_team_ai_settings,
    is_near_claude_budget,
    log_model_call,
    resolve_feature_mode,
)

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
) -> tuple[str, dict[str, Any]]:
    """
    Run cascade and return (text, trace metadata).
    When db/team_id omitted, falls back to claude-only via legacy path.
    """
    trace: dict[str, Any] = {"feature": feature, "mode": "claude-only", "cached": False}

    if db is None or not team_id:
        from app.services.ai_providers.registry import generate_text_claude

        result = await generate_text_claude(prompt, system=system, max_tokens=max_tokens)
        trace.update({"finalProvider": result.provider, "mode": "aws-first" if result.provider == "bedrock" else "claude-only"})
        return result.text, trace

    settings = await get_team_ai_settings(db, team_id)
    near_budget, budget_pct = await is_near_claude_budget(db, team_id)
    mode: CascadeMode = resolve_feature_mode(settings, feature, near_budget=near_budget)
    trace["mode"] = mode
    trace["budgetUsedPct"] = budget_pct

    cached = get_cached_text(feature, system, prompt, mode)
    if cached:
        trace["cached"] = True
        trace["finalProvider"] = "cache"
        return cached, trace

    if mode == "claude-only":
        from app.config import settings as app_settings
        from app.services.ai_providers.registry import generate_text_claude

        if app_settings.bedrock_prefer_over_claude and app_settings.bedrock_configured():
            result = await generate_text_with_fallback(
                prompt,
                system=system,
                max_tokens=max_tokens,
                provider_order=settings.free_text_provider_order,
            )
        else:
            claude = ClaudeProvider()
            if claude.is_available():
                result = await claude.generate_text(prompt, system=system, max_tokens=max_tokens)
            else:
                result = await generate_text_with_fallback(
                    prompt,
                    system=system,
                    max_tokens=max_tokens,
                    provider_order=settings.free_text_provider_order,
                )
        trace["finalProvider"] = result.provider
        await log_model_call(
            db, team_id=team_id, client_id=client_id, feature=feature, mode=mode,
            provider=result.provider, model=result.model,
            input_tokens=result.input_tokens, output_tokens=result.output_tokens,
            stage="final", user_id=user_id,
        )
        set_cached_text(feature, system, prompt, mode, result.text)
        return result.text, trace

    if mode == "free-only":
        result = await generate_text_with_fallback(
            prompt,
            system=system,
            max_tokens=max_tokens,
            provider_order=settings.free_text_provider_order,
        )
        trace["draftProvider"] = result.provider
        trace["finalProvider"] = result.provider
        await log_model_call(
            db,
            team_id=team_id,
            client_id=client_id,
            feature=feature,
            mode=mode,
            provider=result.provider,
            model=result.model,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            stage="final",
            user_id=user_id,
        )
        set_cached_text(feature, system, prompt, mode, result.text)
        return result.text, trace

    # draft+finalize
    draft_result = await generate_text_with_fallback(
        prompt,
        system=f"{system}\n\n{DRAFT_RULES}".strip(),
        max_tokens=min(max_tokens, 900),
        provider_order=settings.free_text_provider_order,
    )
    trace["draftProvider"] = draft_result.provider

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
    trace["finalProvider"] = final_result.provider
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
    set_cached_text(feature, system, prompt, mode, final_result.text)
    return final_result.text, trace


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
) -> tuple[Any, dict[str, Any]]:
    raw, trace = await cascade_generate_text(
        db, prompt, system=system, max_tokens=max_tokens,
        feature=feature, team_id=team_id, client_id=client_id, user_id=user_id,
    )
    return extract_json(raw), trace
