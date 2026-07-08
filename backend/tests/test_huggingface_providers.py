"""Hugging Face router text + InferenceClient image providers."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.ai_providers.huggingface import HuggingFaceProvider
from app.services.ai_providers.huggingface_text import HuggingFaceTextProvider


@pytest.mark.asyncio
async def test_hf_text_router_success():
    provider = HuggingFaceTextProvider()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [{"message": {"content": "Space fact one."}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }

    with patch.object(provider, "is_available", return_value=True), patch(
        "app.services.ai_providers.huggingface_text.settings"
    ) as cfg, patch("app.services.ai_providers.huggingface_text.httpx.AsyncClient") as client_cls:
        cfg.huggingface_api_key = "hf_test"
        cfg.huggingface_text_model = "moonshotai/Kimi-K2-Instruct-0905"
        client = AsyncMock()
        client.__aenter__.return_value = client
        client.__aexit__.return_value = None
        client.post = AsyncMock(return_value=mock_response)
        client_cls.return_value = client

        result = await provider.generate_text("List space facts", max_tokens=100)

    assert result.text == "Space fact one."
    assert result.provider == "huggingface_text"
    call_json = client.post.call_args.kwargs["json"]
    assert call_json["model"] == "moonshotai/Kimi-K2-Instruct-0905"
    assert client.post.call_args.args[0] == "https://router.huggingface.co/v1/chat/completions"


@pytest.mark.asyncio
async def test_hf_image_inference_client():
    provider = HuggingFaceProvider()
    fake_png = b"\x89PNG fake"

    with patch.object(provider, "is_available", return_value=True), patch(
        "app.services.ai_providers.huggingface.settings"
    ) as cfg, patch(
        "app.services.ai_providers.huggingface.asyncio.to_thread",
        new_callable=AsyncMock,
        return_value=(fake_png, "image/png"),
    ):
        cfg.huggingface_api_key = "hf_test"
        cfg.huggingface_image_model = "black-forest-labs/FLUX.1-dev"
        cfg.huggingface_inference_provider = "wavespeed"

        result = await provider.generate_image("A dragon over a castle")

    assert result.image_bytes == fake_png
    assert result.model == "black-forest-labs/FLUX.1-dev"
    assert result.meta.get("inferenceProvider") == "wavespeed"
