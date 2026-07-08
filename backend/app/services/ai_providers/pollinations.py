"""Pollinations keyless image provider."""

from __future__ import annotations

from urllib.parse import quote

import httpx

from app.services.ai_providers.base import ImageGenerateResult, ImageProvider
from app.services.ai_service import AIServiceError


class PollinationsProvider(ImageProvider):
    name = "pollinations"

    def is_available(self) -> bool:
        return True  # keyless

    async def generate_image(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        seed: int | None = None,
        negative_prompt: str = "",
        **kwargs: object,
    ) -> ImageGenerateResult:
        url = (
            f"https://image.pollinations.ai/prompt/{quote(prompt[:800])}"
            f"?width={width}&height={height}&nologo=true"
        )
        if seed is not None:
            url += f"&seed={seed}"
        if negative_prompt:
            url += f"&negative={quote(negative_prompt[:200])}"
        async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
            for attempt in range(2):
                try:
                    res = await client.get(url)
                    break
                except httpx.TimeoutException as exc:
                    if attempt == 0:
                        continue
                    raise AIServiceError("Pollinations timed out", status_code=504) from exc
            if res.status_code == 429:
                raise AIServiceError("Pollinations rate limited", status_code=429)
            if res.status_code >= 400:
                raise AIServiceError(f"Pollinations error {res.status_code}")
            content = res.content
            if len(content) < 1000:
                raise AIServiceError("Pollinations returned invalid image")
            if not content[:3] == b"\xff\xd8\xff" and content[:8] != b"\x89PNG\r\n\x1a\n":
                raise AIServiceError("Pollinations returned non-image data")
        mime = res.headers.get("content-type", "image/jpeg").split(";")[0]
        return ImageGenerateResult(
            image_bytes=content,
            mime_type=mime,
            provider=self.name,
            model="pollinations",
            prompt_used=prompt,
        )
