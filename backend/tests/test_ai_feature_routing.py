"""Every AI feature resolves to the correct cascade mode from Settings."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.ai_settings import AISettings
from app.services.ai_features import FEATURE_REGISTRY, get_feature_spec
from app.services.ai_settings_service import resolve_feature_mode
from tests.conftest import TEST_CLIENT_ID


def _settings(**mode_overrides) -> AISettings:
    data = AISettings().model_dump(by_alias=True)
    data["featureModes"] = {**data.get("featureModes", {}), **mode_overrides}
    return AISettings.model_validate(data)


@pytest.mark.parametrize("feature,expected", [
    (spec.key, spec.default_mode) for spec in FEATURE_REGISTRY
])
def test_registry_default_modes_match_spec(feature: str, expected: str):
    spec = get_feature_spec(feature)
    assert spec is not None
    assert spec.default_mode == expected


@pytest.mark.parametrize("feature,expected", [
    ("email", "draft+finalize"),
    ("email_subject", "draft+finalize"),
    ("social", "draft+finalize"),
    ("social_reply", "draft+finalize"),
    ("crm_summarize", "free-only"),
    ("thread_summary", "free-only"),
    ("report_summary", "free-only"),
    ("chat", "claude-only"),
    ("deals_at_risk", "claude-only"),
    ("ads_optimize", "claude-only"),
    ("data_query", "draft+finalize"),
    ("translate", "free-only"),
    ("transcribe", "free-only"),
])
def test_key_features_have_expected_defaults(feature: str, expected: str):
    spec = get_feature_spec(feature)
    assert spec is not None
    assert spec.default_mode == expected


def test_resolve_respects_team_override():
    settings = _settings(email="free-only")
    mode = resolve_feature_mode(settings, "email", near_budget=False)
    assert mode == "free-only"


def test_near_budget_downgrades_draft_to_free():
    settings = _settings()
    mode = resolve_feature_mode(settings, "email", near_budget=True)
    assert mode == "free-only"


def test_near_budget_keeps_claude_only():
    settings = _settings()
    mode = resolve_feature_mode(settings, "chat", near_budget=True)
    assert mode == "claude-only"


@pytest.mark.asyncio
async def test_draft_finalize_output_preserves_brand_voice():
    """Claude finalize step receives brand rules in system prompt."""
    from app.services.ai_cascade import FINALIZE_RULES, cascade_generate_text
    from app.services.ai_client_context import (
        ROLE_EMAIL,
        ClientAIPackage,
        build_client_system,
        extract_context_used,
    )
    from app.services.ai_providers.base import TextGenerateResult

    client = {
        "_id": TEST_CLIENT_ID,
        "brandProfile": {
            "brandName": "Sahaj Clinic",
            "voice": {"doSay": ["doctor-led"], "dontSay": ["miracle cure"]},
            "offerings": [{"name": "Detox Program"}],
        },
    }
    ctx = extract_context_used(client)
    pkg = ClientAIPackage(str(TEST_CLIENT_ID), "KB", ctx)
    system = build_client_system(ROLE_EMAIL, pkg)

    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    draft = TextGenerateResult(
        text="Try our miracle cure detox!",
        provider="groq",
        model="llama",
        input_tokens=10,
        output_tokens=20,
    )
    final = TextGenerateResult(
        text="Book our doctor-led Detox Program today.",
        provider="claude",
        model="claude-sonnet-4-6",
        input_tokens=30,
        output_tokens=15,
    )

    with patch(
        "app.services.ai_cascade.get_team_ai_settings",
        new_callable=AsyncMock,
        return_value=_settings(),
    ), patch(
        "app.services.ai_cascade.is_near_claude_budget",
        new_callable=AsyncMock,
        return_value=(False, 10.0),
    ), patch(
        "app.services.ai_prompts.apply_versioned_system",
        new_callable=AsyncMock,
        return_value=(system, {}),
    ), patch(
        "app.services.brain.interactions.ensure_trace_interaction",
        new_callable=AsyncMock,
        side_effect=lambda *a, **kw: kw.get("trace", {}),
    ), patch(
        "app.services.ai_cascade._draft_with_chain",
        new_callable=AsyncMock,
        return_value=(draft, [{"provider": "groq", "ok": True}], []),
    ), patch(
        "app.services.ai_cascade.generate_finalize_text",
        new_callable=AsyncMock,
        return_value=final,
    ) as finalize_mock:

        text, trace = await cascade_generate_text(
            mock_db,
            "Write email",
            system=system,
            feature="email",
            team_id=TEST_CLIENT_ID,
            skip_brain=True,
        )

    assert trace["mode"] == "draft+finalize"
    assert "doctor-led" in text
    assert "miracle" not in text.lower()
    finalize_system = finalize_mock.call_args.kwargs["system"]
    assert FINALIZE_RULES.strip() in finalize_system
