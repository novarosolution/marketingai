"""Run guardrails on AI output using team settings + Brain context."""

from __future__ import annotations

from typing import Literal

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai import ContextUsedSummary
from app.models.ai_guardrails import (
    ContentType,
    GuardrailCheckKind,
    GuardrailFeatureConfig,
    GuardrailIssue,
    GuardrailReport,
    DEFAULT_GUARDRAIL_CHECKS,
)
from app.services.ai_features import FEATURE_REGISTRY
from app.services.ai_guardrails.checks import content_type_for_feature, run_checks
from app.services.ai_settings_service import get_team_ai_settings

CONTENT_FEATURES = frozenset(
    spec.key
    for spec in FEATURE_REGISTRY
    if spec.category in ("content", "strategy", "crm")
)


def default_guardrail_features() -> dict[str, dict]:
    """Default: enabled for content-facing features."""
    out: dict[str, dict] = {}
    for spec in FEATURE_REGISTRY:
        enabled = spec.category == "content" or spec.key in (
            "email",
            "social",
            "studio",
            "messaging_broadcast",
            "chat",
            "assistant_command",
        )
        out[spec.key] = GuardrailFeatureConfig(enabled=enabled).model_dump(by_alias=True)
    return out


def resolve_feature_guardrails(
    settings_raw: dict,
    feature: str,
) -> tuple[bool, list[GuardrailCheckKind]]:
    if not settings_raw.get("guardrailsEnabled", True):
        return False, []

    features = settings_raw.get("guardrailFeatures") or default_guardrail_features()
    cfg_raw = features.get(feature) or features.get("_default")
    if not cfg_raw:
        cfg = GuardrailFeatureConfig(enabled=feature in CONTENT_FEATURES)
    else:
        cfg = GuardrailFeatureConfig.model_validate(cfg_raw)

    if not cfg.enabled:
        return False, []

    checks = cfg.checks
    enabled: list[GuardrailCheckKind] = []
    if checks.fact_check:
        enabled.append("fact_check")
    if checks.brand_safety:
        enabled.append("brand_safety")
    if checks.hallucination:
        enabled.append("hallucination")
    if checks.compliance:
        enabled.append("compliance")
    return True, enabled


def build_report(issues: list[GuardrailIssue], checks_run: list[GuardrailCheckKind]) -> GuardrailReport:
    has_block = any(i.severity == "block" for i in issues)
    passed = len(issues) == 0
    if passed:
        summary = "All guardrail checks passed (estimate)."
    elif has_block:
        summary = f"{len(issues)} issue(s) found — review required before client delivery."
    else:
        summary = f"{len(issues)} warning(s) — review recommended."

    return GuardrailReport(
        passed=passed,
        isEstimate=True,
        requiresReview=not passed,
        issues=issues,
        checksRun=checks_run,
        summary=summary,
    )


async def _brain_corpus(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    client_id: str | None,
    query: str,
) -> str:
    try:
        from app.services.brain.rag import build_rag_context

        block, _ = await build_rag_context(
            db,
            team_id=team_id,
            query=query[:500],
            client_id=client_id,
            task_type="content",
            limit=3,
            min_score=0.28,
        )
        return block
    except Exception:
        return ""


async def run_guardrails_on_output(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    feature: str,
    output_text: str,
    client_id: str | None = None,
    context_used: ContextUsedSummary | None = None,
    content_type: ContentType | None = None,
    brain_text: str | None = None,
) -> GuardrailReport:
    settings = await get_team_ai_settings(db, team_id)
    settings_raw = settings.model_dump(by_alias=True)
    enabled, check_kinds = resolve_feature_guardrails(settings_raw, feature)
    if not enabled or not check_kinds:
        return GuardrailReport(
            passed=True,
            isEstimate=True,
            requiresReview=False,
            checksRun=[],
            summary="Guardrails disabled for this feature.",
        )

    ctype = content_type or content_type_for_feature(feature)
    corpus = brain_text
    if corpus is None and db is not None and team_id:
        corpus = await _brain_corpus(
            db, team_id=team_id, client_id=client_id, query=output_text[:400]
        )

    issues, ran = run_checks(
        output_text,
        enabled=check_kinds,
        context=context_used,
        brain_text=corpus or "",
        content_type=ctype,
    )
    return build_report(issues, ran)
