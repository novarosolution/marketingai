"""Image generation fallback chain tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.ai_providers.base import ImageGenerateResult
from app.services.ai_providers.registry import (
    build_image_chain,
    generate_image_with_fallback,
)
from app.services.ai_providers.pollinations import PollinationsProvider
from app.services.ai_service import AIServiceError


def _fake_image(provider: str) -> ImageGenerateResult:
    # Minimal PNG header + padding
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 2000
    return ImageGenerateResult(
        image_bytes=png,
        mime_type="image/png",
        provider=provider,
        model=provider,
        prompt_used="test prompt",
    )


@pytest.mark.asyncio
async def test_image_fallback_tries_pollinations_after_bedrock_fails():
    bedrock_fail = AIServiceError("Bedrock model access not enabled", status_code=403)
    pollinations_ok = _fake_image("pollinations")

    with patch(
        "app.services.ai_providers.registry.BedrockImageProvider"
    ) as bedrock_cls, patch(
        "app.services.ai_providers.registry.PollinationsProvider"
    ) as poll_cls, patch(
        "app.services.ai_providers.registry.HuggingFaceProvider"
    ) as hf_cls, patch(
        "app.services.ai_providers.registry.CloudflareProvider"
    ) as cf_cls, patch(
        "app.services.ai_providers.registry.build_image_chain",
        return_value=[bedrock_cls, poll_cls, hf_cls],
    ):
        bedrock_cls.return_value.is_available.return_value = True
        bedrock_cls.return_value.generate_image = AsyncMock(side_effect=bedrock_fail)
        bedrock_cls.return_value.name = "bedrock"
        bedrock_cls.name = "bedrock"
        poll_cls.return_value.is_available.return_value = True
        poll_cls.return_value.generate_image = AsyncMock(return_value=pollinations_ok)
        poll_cls.return_value.name = "pollinations"
        poll_cls.name = "pollinations"
        hf_cls.return_value.is_available.return_value = False
        cf_cls.return_value.is_available.return_value = False

        result = await generate_image_with_fallback("A sunset over mountains")

    assert result.provider == "pollinations"
    assert result.meta["attempts"][0]["provider"] == "bedrock"
    assert result.meta["attempts"][0]["ok"] is False
    assert result.meta["attempts"][1]["ok"] is True


@pytest.mark.asyncio
async def test_image_all_providers_fail_raises():
    class FailProvider:
        name = "fail"

        def is_available(self):
            return True

        async def generate_image(self, prompt, *, width=1024, height=1024, **kwargs):
            raise AIServiceError("failed", status_code=502)

    with patch("app.services.ai_providers.registry.build_image_chain", return_value=[FailProvider, FailProvider]):
        with pytest.raises(AIServiceError, match="Image generation failed"):
            await generate_image_with_fallback("test")


@pytest.mark.asyncio
async def test_generate_client_image_saves_asset():
    from app.services.ai_image import generate_client_image

    mock_db = MagicMock()
    mock_db.assets.insert_one = AsyncMock(return_value=MagicMock(inserted_id="abc123"))
    mock_db.studio_generations.insert_one = AsyncMock(return_value=MagicMock(inserted_id="hist123"))

    image = _fake_image("pollinations")
    image.meta["attempts"] = [{"provider": "pollinations", "ok": True}]

    pkg_mock = MagicMock()
    pkg_mock.context_used = None

    with patch(
        "app.services.ai_image.prepare_client_ai",
        new_callable=AsyncMock,
        return_value=pkg_mock,
    ), patch(
        "app.services.ai_image.cascade_generate_json",
        new_callable=AsyncMock,
        side_effect=[
            ({"prompt": "brand prompt", "negativePrompt": ""}, {"mode": "draft+finalize"}),
            ({"caption": "Great post", "altText": "Wellness image", "tags": ["wellness"]}, {}),
        ],
    ), patch(
        "app.services.ai_image.get_brand_kit",
        new_callable=AsyncMock,
        return_value=None,
    ), patch(
        "app.services.ai_image.generate_image_with_fallback",
        new_callable=AsyncMock,
        return_value=image,
    ), patch(
        "app.services.ai_image.upload_bytes",
        new_callable=AsyncMock,
        return_value=("http://example.com/img.png", "key"),
    ), patch(
        "app.services.ai_image.log_model_call",
        new_callable=AsyncMock,
    ):
        result = await generate_client_image(
            mock_db,
            client_id="507f1f77bcf86cd799439011",
            brief="Wellness clinic hero",
            team_id="507f1f77bcf86cd799439012",
        )

    assert result["imageProvider"] == "pollinations"
    assert result["assetId"] == "abc123"
    assert result["caption"] == "Great post"
    mock_db.assets.insert_one.assert_awaited_once()


def test_build_image_chain_pollinations_always_present():
    names = [c().name for c in build_image_chain(premium=False)]
    assert PollinationsProvider().name in names


def test_premium_chain_includes_pollinations_after_paid():
    names = [c().name for c in build_image_chain(premium=True)]
    assert "pollinations" in names
    # Pollinations must appear before HF/Cloudflare fallbacks
    pi = names.index("pollinations")
    for later in ("huggingface", "cloudflare"):
        if later in names:
            assert pi < names.index(later)
