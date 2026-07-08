"""Mock image provider — 1x1 PNG placeholder."""

from __future__ import annotations

import base64

from app.services.ai_providers.base import ImageGenerateResult, ImageProvider

# Minimal valid 1x1 PNG
_PLACEHOLDER_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class MockImageProvider(ImageProvider):
    name = "mock"

    def is_available(self) -> bool:
        return True

    async def generate_image(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        **kwargs: object,
    ) -> ImageGenerateResult:
        return ImageGenerateResult(
            image_bytes=_PLACEHOLDER_PNG,
            mime_type="image/png",
            provider=self.name,
            model="mock",
            prompt_used=prompt,
            mock=True,
            meta={"note": "Configure image provider keys for real generation"},
        )
