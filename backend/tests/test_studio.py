"""Studio hub tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId

from app.services.ai_providers.base import ImageGenerateResult
from app.services.ai_providers.registry import generate_image_with_fallback
from app.services.studio_service import build_image_zip, export_text_content, generate_studio_content


def _fake_image(provider: str) -> ImageGenerateResult:
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 2000
    return ImageGenerateResult(
        image_bytes=png,
        mime_type="image/png",
        provider=provider,
        model=provider,
        prompt_used="test",
    )


@pytest.mark.asyncio
async def test_image_fallback_reaches_pollinations():
    bedrock_fail = __import__("app.services.ai_service", fromlist=["AIServiceError"]).AIServiceError(
        "Bedrock model access not enabled", status_code=403
    )
    with patch("app.services.ai_providers.registry.BedrockImageProvider") as bedrock_cls, patch(
        "app.services.ai_providers.registry.PollinationsProvider"
    ) as poll_cls, patch("app.services.ai_providers.registry.HuggingFaceProvider") as hf_cls, patch(
        "app.services.ai_providers.registry.CloudflareProvider"
    ) as cf_cls:
        bedrock_cls.return_value.is_available.return_value = True
        bedrock_cls.return_value.generate_image = AsyncMock(side_effect=bedrock_fail)
        poll_cls.return_value.is_available.return_value = True
        poll_cls.return_value.generate_image = AsyncMock(return_value=_fake_image("pollinations"))
        hf_cls.return_value.is_available.return_value = False
        cf_cls.return_value.is_available.return_value = False
        result = await generate_image_with_fallback("A green leaf icon")
    assert result.provider == "pollinations"
    assert len(result.image_bytes) > 1000


def test_export_text_produces_valid_bytes():
    data, mime, name = export_text_content("# Hello\n\nWorld", "md")
    assert b"Hello" in data
    assert mime == "text/markdown"
    assert name.endswith(".md")


def test_build_image_zip_valid():
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 100
    zdata = build_image_zip([("a.png", png), ("b.png", png)])
    assert zdata[:2] == b"PK"
    assert len(zdata) > 200


@pytest.mark.asyncio
async def test_generate_studio_content_saves_history():
    mock_db = MagicMock()
    mock_db.studio_generations.insert_one = AsyncMock(return_value=MagicMock(inserted_id=ObjectId()))

    pkg_mock = MagicMock()
    pkg_mock.context_used = None

    with patch(
        "app.services.studio_service.prepare_client_ai",
        new_callable=AsyncMock,
        return_value=pkg_mock,
    ), patch(
        "app.services.ai_settings_service.get_team_ai_settings",
        new_callable=AsyncMock,
    ) as settings_mock, patch(
        "app.services.studio_service.cascade_generate_json",
        new_callable=AsyncMock,
        return_value=({"output": "Great caption #wellness", "variants": ["v2"]}, {"finalProvider": "groq", "finalModel": "llama"}),
    ):
        from app.models.ai_settings import AISettings

        settings_mock.return_value = AISettings()
        result = await generate_studio_content(
            mock_db,
            client_id=str(ObjectId()),
            kind="social_caption",
            topic="Wellness tip",
            team_id=ObjectId(),
        )
    assert "Great caption" in result["output"]
    assert result["modelProvider"] == "groq"
    mock_db.studio_generations.insert_one.assert_awaited_once()


@pytest.mark.asyncio
async def test_download_image_bytes_png():
    from app.services.ai_image import download_image_bytes

    raw = b"fake-image-bytes-for-test"
    mock_db = MagicMock()

    with patch("app.utils.crud.get_doc_or_404", new_callable=AsyncMock, return_value={"url": "http://example.com/x.png"}), patch(
        "httpx.AsyncClient"
    ) as client_cls, patch(
        "app.services.ai_image.convert_image_format", return_value=raw
    ):
        mock_client = AsyncMock()
        mock_res = MagicMock()
        mock_res.content = raw
        mock_res.raise_for_status = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_res)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        client_cls.return_value = mock_client

        data, mime = await download_image_bytes(mock_db, str(ObjectId()), fmt="png")
    assert mime == "image/png"
    assert data == raw
