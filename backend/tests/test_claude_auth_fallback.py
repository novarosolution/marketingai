"""Claude auth failure should fall back to free providers."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.ai_cascade import cascade_generate_text
from app.services.ai_providers.base import TextGenerateResult
from app.services.ai_service import AIServiceError
from tests.conftest import TEST_CLIENT_ID
from tests.test_ai_cascade import _team_settings


@pytest.mark.asyncio
async def test_claude_only_falls_back_when_api_key_invalid():
    mock_db = MagicMock()
    mock_db.ai_model_calls.insert_one = AsyncMock()

    groq_result = TextGenerateResult(
        text="Groq fallback strategy",
        provider="groq",
        model="llama-3.3-70b-versatile",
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
        "app.services.ai_prompts.apply_versioned_system",
        new_callable=AsyncMock,
        return_value=("", {}),
    ), patch(
        "app.services.brain.interactions.ensure_trace_interaction",
        new_callable=AsyncMock,
        side_effect=lambda *a, **kw: kw.get("trace", {}),
    ), patch(
        "app.services.ai_cascade.get_cached_text",
        return_value=None,
    ), patch(
        "app.services.ai_cascade.ClaudeProvider"
    ) as claude_cls, patch(
        "app.services.ai_cascade.generate_text_with_fallback",
        new_callable=AsyncMock,
        return_value=groq_result,
    ) as fallback_mock:
        claude_cls.return_value.is_available.return_value = True
        claude_cls.return_value.generate_text = AsyncMock(
            side_effect=AIServiceError(
                "Claude API key invalid — generate a new key at console.anthropic.com",
                status_code=401,
            )
        )

        text, trace = await cascade_generate_text(
            mock_db,
            "Revenue strategy",
            system="sys",
            feature="strategy",
            team_id=TEST_CLIENT_ID,
            skip_brain=True,
        )

    assert text == "Groq fallback strategy"
    assert trace["finalProvider"] == "groq"
    fallback_mock.assert_awaited_once()
