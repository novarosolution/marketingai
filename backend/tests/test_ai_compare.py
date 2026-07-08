"""Multi-AI compare and routing tests."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId

from app.models.ai_settings import AISettings
from app.services.ai_compare import compare_text_models, merge_text_results
from app.services.ai_providers.base import TextGenerateResult
from app.services.ai_task_routing import get_task_routing


def _team_settings():
    return AISettings.model_validate(AISettings().model_dump(by_alias=True))


def test_task_routing_studio():
    r = get_task_routing("studio")
    assert r.recommended_label
    assert "groq" in r.draft_providers


@pytest.mark.asyncio
async def test_compare_text_runs_parallel():
    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    async def fake_run(pid, prompt, *, system, max_tokens):
        return TextGenerateResult(
            text=f"output from {pid}",
            provider=pid,
            model=f"{pid}-model",
            input_tokens=1,
            output_tokens=2,
        )

    with patch("app.services.ai_compare._run_text_provider", side_effect=fake_run):
        data = await compare_text_models(
            mock_db,
            prompt="Hello",
            providers=["groq", "gemini", "bedrock"],
            team_id=ObjectId(),
        )

    assert len(data["results"]) == 3
    providers = {r["provider"] for r in data["results"]}
    assert providers == {"groq", "gemini", "bedrock"}
    for r in data["results"]:
        assert r["ok"] is True
        assert r["latencyMs"] >= 0


@pytest.mark.asyncio
async def test_merge_produces_final():
    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    final = TextGenerateResult(
        text="Merged best answer",
        provider="bedrock",
        model="nova",
        input_tokens=10,
        output_tokens=20,
    )

    with patch(
        "app.services.ai_compare.generate_finalize_text",
        new_callable=AsyncMock,
        return_value=final,
    ):
        data = await merge_text_results(
            mock_db,
            drafts=[
                {"provider": "groq", "providerLabel": "Groq", "output": "Draft A"},
                {"provider": "gemini", "providerLabel": "Gemini", "output": "Draft B"},
            ],
            prompt="Write caption",
            team_id=ObjectId(),
        )

    assert "Merged" in data["output"]
    assert data["mergedBy"] == "bedrock"
    assert data["mode"] == "merged"


@pytest.mark.asyncio
async def test_draft_chain_records_fallback_substitution():
    from app.services.ai_cascade import _draft_with_chain
    from app.services.ai_service import AIServiceError

    groq_ok = TextGenerateResult(
        text="After fallback",
        provider="gemini",
        model="gemini-flash",
        input_tokens=5,
        output_tokens=8,
    )

    class FailGroq:
        def is_available(self):
            return True

        async def generate_text(self, *a, **kw):
            raise AIServiceError("429 rate limit", status_code=429)

    class OkGemini:
        def is_available(self):
            return True

        async def generate_text(self, *a, **kw):
            return groq_ok

    with patch(
        "app.services.ai_cascade.TEXT_PROVIDER_CLASSES",
        {"groq": FailGroq, "gemini": OkGemini},
    ), patch("app.services.ai_cascade.ClaudeProvider"):
        result, chain, subs = await _draft_with_chain(
            "test", system="", max_tokens=100, provider_order=["groq", "gemini"]
        )

    assert result.provider == "gemini"
    assert any(not c["ok"] for c in chain)
    assert any("failed" in s.lower() or "→" in s for s in subs)


@pytest.mark.asyncio
async def test_cascade_forced_provider():
    from app.services.ai_cascade import cascade_generate_text

    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    groq_result = TextGenerateResult(
        text="forced output",
        provider="groq",
        model="llama",
        input_tokens=5,
        output_tokens=10,
    )

    with patch(
        "app.services.ai_cascade.get_team_ai_settings",
        new_callable=AsyncMock,
        return_value=_team_settings(),
    ), patch(
        "app.services.ai_cascade.is_near_claude_budget",
        new_callable=AsyncMock,
        return_value=(False, 0.0),
    ), patch(
        "app.services.ai_prompts.apply_versioned_system",
        new_callable=AsyncMock,
        return_value=("", {}),
    ), patch(
        "app.services.brain.interactions.ensure_trace_interaction",
        new_callable=AsyncMock,
        side_effect=lambda *a, **kw: kw.get("trace", {}),
    ), patch(
        "app.services.ai_cascade._run_forced_provider",
        new_callable=AsyncMock,
        return_value=groq_result,
    ):
        text, trace = await cascade_generate_text(
            mock_db,
            "test",
            feature="studio",
            team_id=ObjectId(),
            forced_provider="groq",
            skip_brain=True,
        )

    assert text == "forced output"
    assert trace["mode"] == "forced"
    assert trace["finalProvider"] == "groq"
