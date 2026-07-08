"""LLM narrative layer — free models for patterns, Claude/Bedrock for recommendations."""

from __future__ import annotations

import json
import logging
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.predictions import PredictionBase

logger = logging.getLogger(__name__)

PATTERN_SYSTEM = """You summarize CRM/marketing data patterns for an agency dashboard.
Output 2-3 concise factual sentences. No recommendations. No invented numbers.
Prefix with: "Pattern signals (estimate):"""

RECOMMEND_SYSTEM = """You are a marketing strategist for an Indian agency (INR, IST timezone).
Given factual prediction signals, write ONE actionable recommendation (2 sentences max).
This is an estimate — say "likely" or "suggest" never "will". Do not claim anything was sent or spent.
Return plain text only."""


def _facts_blob(prediction: PredictionBase) -> str:
    data = prediction.model_dump(by_alias=True)
    for key in ("recommendation", "patternSummary", "narrativeTrace", "suggestedAction"):
        data.pop(key, None)
    return json.dumps(data, default=str)[:4000]


def _heuristic_pattern(prediction: PredictionBase) -> str:
    joined = "; ".join(prediction.reasons[:4]) if prediction.reasons else "Limited historical data"
    return f"Pattern signals (estimate): {joined}."


async def enrich_prediction_narrative(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    client_id: str | None,
    user_id,
    prediction: PredictionBase,
    skip_llm: bool = False,
) -> PredictionBase:
    """Add patternSummary (free model) and recommendation (Claude) with heuristic fallback."""
    if skip_llm or not team_id:
        prediction.pattern_summary = _heuristic_pattern(prediction)
        if not prediction.recommendation:
            prediction.recommendation = "Review signals above and choose a draft action to propose."
        return prediction

    facts = _facts_blob(prediction)
    trace: dict[str, Any] = {}

    try:
        from app.services.ai_cascade import cascade_generate_text

        pattern_prompt = f"Summarize these prediction facts:\n{facts}"
        pattern_text, pattern_trace = await cascade_generate_text(
            db,
            pattern_prompt,
            system=PATTERN_SYSTEM,
            max_tokens=180,
            feature="predictions_pattern",
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            skip_brain=True,
            force_mode="free-only",
        )
        prediction.pattern_summary = pattern_text.strip() or _heuristic_pattern(prediction)
        trace["pattern"] = pattern_trace
    except Exception as exc:
        logger.warning("predictions pattern LLM failed: %s", exc)
        prediction.pattern_summary = _heuristic_pattern(prediction)

    try:
        from app.services.ai_cascade import cascade_generate_text

        from app.services.brain.rag import build_rag_context

        rag_query = prediction.recommendation or prediction.pattern_summary or prediction.kind
        rag_block, _sources = await build_rag_context(
            db,
            team_id=team_id,
            query=rag_query,
            client_id=client_id,
            task_type="strategy",
            limit=2,
        )
        rec_prompt = f"""Facts:
{facts}

Pattern summary:
{prediction.pattern_summary}

Write one recommendation for the agency team."""
        system = RECOMMEND_SYSTEM
        if rag_block:
            system = f"{RECOMMEND_SYSTEM}\n\n{rag_block}"

        rec_text, rec_trace = await cascade_generate_text(
            db,
            rec_prompt,
            system=system,
            max_tokens=200,
            feature="predictions_recommend",
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
            skip_brain=True,
            force_mode="claude-only",
        )
        prediction.recommendation = rec_text.strip() or prediction.recommendation
        trace["recommend"] = rec_trace
    except Exception as exc:
        logger.warning("predictions recommend LLM failed: %s", exc)

    prediction.narrative_trace = trace or None
    return prediction
