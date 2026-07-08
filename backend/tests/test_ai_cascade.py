"""Tests for multi-model AI cascade routing and brand voice."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.ai_settings import AISettings
from app.services.ai_cascade import FINALIZE_RULES, cascade_generate_text
from app.services.ai_client_context import (
    ROLE_EMAIL,
    ClientAIPackage,
    build_client_system,
    extract_context_used,
)
from app.services.ai_providers.base import TextGenerateResult
from tests.conftest import TEST_CLIENT_ID

SAHAJ_CLIENT = {
    "_id": TEST_CLIENT_ID,
    "name": "Sahaj Clinic",
    "brandProfile": {
        "brandName": "Sahaj Clinic",
        "oneLiner": "Trusted Ayurvedic wellness.",
        "offerings": [{"name": "Seasonal Detox Program"}],
        "voice": {
            "tone": "warm, trustworthy",
            "doSay": ["doctor-led"],
            "dontSay": ["miracle cure"],
        },
    },
}


def _team_settings(**overrides):
    data = AISettings().model_dump(by_alias=True)
    data.update(overrides)
    return AISettings.model_validate(data)


def _prompt_patch():
    return patch(
        "app.services.ai_prompts.apply_versioned_system",
        new_callable=AsyncMock,
        return_value=("", {}),
    )


def _trace_patch():
    return patch(
        "app.services.brain.interactions.ensure_trace_interaction",
        new_callable=AsyncMock,
        side_effect=lambda *a, **kw: kw.get("trace", {}),
    )


@pytest.mark.asyncio
async def test_cascade_claude_only_skips_draft():
    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    claude_result = TextGenerateResult(
        text='{"ok": true}',
        provider="claude",
        model="claude-sonnet-4-6",
        input_tokens=10,
        output_tokens=20,
    )

    with patch(
        "app.services.ai_cascade.get_team_ai_settings",
        new_callable=AsyncMock,
        return_value=_team_settings(),
    ), patch(
        "app.services.ai_cascade.is_near_claude_budget",
        new_callable=AsyncMock,
        return_value=(False, 10.0),
    ), patch(
        "app.services.ai_cascade.ClaudeProvider"
    ) as claude_cls, patch(
        "app.services.ai_cascade.generate_text_with_fallback",
        new_callable=AsyncMock,
    ) as free_mock, _prompt_patch(), _trace_patch():
        claude_cls.return_value.is_available.return_value = True
        claude_cls.return_value.generate_text = AsyncMock(return_value=claude_result)

        text, trace = await cascade_generate_text(
            mock_db,
            "Analyze strategy",
            system="sys",
            feature="strategy",
            team_id=TEST_CLIENT_ID,
            skip_brain=True,
        )

    assert text == '{"ok": true}'
    assert trace["mode"] == "claude-only"
    assert trace["finalProvider"] == "claude"
    free_mock.assert_not_called()


@pytest.mark.asyncio
async def test_cascade_free_only_uses_free_provider():
    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    free_result = TextGenerateResult(
        text="Alt text for image",
        provider="groq",
        model="llama",
        input_tokens=5,
        output_tokens=8,
    )

    with patch(
        "app.services.ai_cascade.get_team_ai_settings",
        new_callable=AsyncMock,
        return_value=_team_settings(),
    ), patch(
        "app.services.ai_cascade.is_near_claude_budget",
        new_callable=AsyncMock,
        return_value=(False, 5.0),
    ), patch(
        "app.services.ai_cascade._draft_with_chain",
        new_callable=AsyncMock,
        return_value=(free_result, [{"provider": "groq", "ok": True}], []),
    ), patch(
        "app.services.ai_cascade.ClaudeProvider"
    ) as claude_cls, _prompt_patch(), _trace_patch():
        claude_cls.return_value.is_available.return_value = True

        text, trace = await cascade_generate_text(
            mock_db,
            "Describe image",
            system="sys",
            feature="alt_text",
            team_id=TEST_CLIENT_ID,
            skip_brain=True,
        )

    assert text == "Alt text for image"
    assert trace["mode"] == "free-only"
    assert trace["draftProvider"] == "groq"
    assert trace["finalProvider"] == "groq"
    claude_cls.return_value.generate_text.assert_not_called()


@pytest.mark.asyncio
async def test_cascade_draft_finalize_polishes_with_claude():
    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    draft = TextGenerateResult(
        text="Rough email about detox. Maybe miracle cure?",
        provider="gemini",
        model="gemini-flash",
        input_tokens=50,
        output_tokens=80,
    )
    final = TextGenerateResult(
        text="Book your doctor-led Seasonal Detox Program today.",
        provider="claude",
        model="claude-sonnet-4-6",
        input_tokens=100,
        output_tokens=40,
    )

    ctx = extract_context_used(SAHAJ_CLIENT)
    pkg = ClientAIPackage(str(TEST_CLIENT_ID), "KB", ctx)
    system = build_client_system(ROLE_EMAIL, pkg)

    with patch(
        "app.services.ai_cascade.get_team_ai_settings",
        new_callable=AsyncMock,
        return_value=_team_settings(),
    ), patch(
        "app.services.ai_cascade.is_near_claude_budget",
        new_callable=AsyncMock,
        return_value=(False, 12.0),
    ), patch(
        "app.services.ai_cascade._draft_with_chain",
        new_callable=AsyncMock,
        return_value=(draft, [{"provider": "gemini", "ok": True}], []),
    ), patch(
        "app.services.ai_cascade.generate_finalize_text",
        new_callable=AsyncMock,
        return_value=final,
    ), _prompt_patch(), _trace_patch():

        text, trace = await cascade_generate_text(
            mock_db,
            "Write promo email for detox program",
            system=system,
            feature="email",
            team_id=TEST_CLIENT_ID,
            skip_brain=True,
        )

    assert "doctor-led" in text
    assert "miracle" not in text.lower()
    assert trace["mode"] == "draft+finalize"
    assert trace["draftProvider"] == "gemini"
    assert trace["finalProvider"] == "claude"


@pytest.mark.asyncio
async def test_near_budget_prefers_free_only():
    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    free_result = TextGenerateResult(
        text="Social post draft",
        provider="groq",
        model="llama",
        input_tokens=10,
        output_tokens=15,
    )

    with patch(
        "app.services.ai_cascade.get_team_ai_settings",
        new_callable=AsyncMock,
        return_value=_team_settings(),
    ), patch(
        "app.services.ai_cascade.is_near_claude_budget",
        new_callable=AsyncMock,
        return_value=(True, 92.0),
    ), patch(
        "app.services.ai_cascade.generate_text_with_fallback",
        new_callable=AsyncMock,
        return_value=free_result,
    ), _prompt_patch(), _trace_patch():
        _, trace = await cascade_generate_text(
            mock_db,
            "Write caption",
            system="sys",
            feature="social",
            team_id=TEST_CLIENT_ID,
            skip_brain=True,
        )

    assert trace["mode"] == "free-only"
    assert trace["budgetUsedPct"] == 92.0


@pytest.mark.asyncio
async def test_claude_only_still_runs_when_near_budget():
    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    claude_result = TextGenerateResult(
        text="Strategic recommendation",
        provider="claude",
        model="claude-sonnet-4-6",
        input_tokens=20,
        output_tokens=30,
    )

    with patch(
        "app.services.ai_cascade.get_team_ai_settings",
        new_callable=AsyncMock,
        return_value=_team_settings(),
    ), patch(
        "app.services.ai_cascade.is_near_claude_budget",
        new_callable=AsyncMock,
        return_value=(True, 95.0),
    ), patch(
        "app.services.ai_cascade.ClaudeProvider"
    ) as claude_cls, _prompt_patch(), _trace_patch():
        claude_cls.return_value.is_available.return_value = True
        claude_cls.return_value.generate_text = AsyncMock(return_value=claude_result)

        _, trace = await cascade_generate_text(
            mock_db,
            "Revenue strategy",
            system="sys",
            feature="strategy",
            team_id=TEST_CLIENT_ID,
            skip_brain=True,
        )

    assert trace["mode"] == "claude-only"


@pytest.mark.asyncio
async def test_bedrock_prefer_maps_claude_only_to_free_chain(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "bedrock_prefer_over_claude", True)
    monkeypatch.setattr(settings, "bedrock_enabled", True)

    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    bedrock_result = TextGenerateResult(
        text="AWS-powered strategy",
        provider="bedrock",
        model="amazon.nova-lite-v1:0",
        input_tokens=10,
        output_tokens=20,
    )

    with patch(
        "app.services.ai_cascade.get_team_ai_settings",
        new_callable=AsyncMock,
        return_value=_team_settings(),
    ), patch(
        "app.services.ai_cascade.is_near_claude_budget",
        new_callable=AsyncMock,
        return_value=(False, 10.0),
    ), patch(
        "app.services.ai_cascade._draft_with_chain",
        new_callable=AsyncMock,
        return_value=(bedrock_result, [{"provider": "bedrock", "ok": True}], []),
    ) as draft_mock, _prompt_patch(), _trace_patch():

        text, trace = await cascade_generate_text(
            mock_db,
            "Revenue strategy",
            system="sys",
            feature="strategy",
            team_id=TEST_CLIENT_ID,
            skip_brain=True,
        )

    assert text == "AWS-powered strategy"
    assert trace["mode"] == "free-only"
    assert trace["finalProvider"] == "bedrock"
    draft_mock.assert_awaited_once()
