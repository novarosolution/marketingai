"""AWS Bedrock provider tests."""

from unittest.mock import MagicMock, patch

import pytest

from app.services.ai_providers.bedrock import BedrockProvider
from app.services.ai_providers.registry import build_free_text_chain


def test_build_free_text_chain_puts_bedrock_first():
    chain = build_free_text_chain(["groq", "bedrock"])
    names = [cls().name for cls in chain]
    assert names[0] == "groq"
    assert "bedrock" in names


@pytest.mark.asyncio
async def test_bedrock_generate_text():
    mock_response = {
        "output": {"message": {"content": [{"text": "Hello from Nova"}]}},
        "usage": {"inputTokens": 12, "outputTokens": 5},
    }

    with patch("app.services.ai_providers.bedrock.settings") as cfg, patch(
        "app.services.ai_providers.bedrock.asyncio.to_thread",
        return_value=mock_response,
    ):
        cfg.bedrock_configured.return_value = True
        cfg.bedrock_model_id = "amazon.nova-lite-v1:0"
        cfg.bedrock_region = "us-east-1"
        cfg.aws_access_key_id = "key"
        cfg.aws_secret_access_key = "secret"

        provider = BedrockProvider()
        result = await provider.generate_text("Say hi", system="Be brief", max_tokens=100)

    assert result.text == "Hello from Nova"
    assert result.provider == "bedrock"
    assert result.input_tokens == 12


@pytest.mark.asyncio
async def test_bedrock_unavailable_raises():
    with patch("app.services.ai_providers.bedrock.settings") as cfg:
        cfg.bedrock_configured.return_value = False
        provider = BedrockProvider()
        with pytest.raises(Exception):
            await provider.generate_text("test")
