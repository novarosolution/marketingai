"""Cloudflare Workers AI image provider."""

from __future__ import annotations

import httpx

from app.config import settings
from app.services.ai_providers.base import ImageGenerateResult, ImageProvider
from app.services.ai_service import AIServiceError


class CloudflareProvider(ImageProvider):
    name = "cloudflare"

    def is_available(self) -> bool:
        return settings.cloudflare_ai_configured()

    async def generate_image(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        **kwargs: object,
    ) -> ImageGenerateResult:
        if not self.is_available():
            raise AIServiceError("Cloudflare AI not configured", status_code=503)
        account = settings.cloudflare_account_id
        model = settings.cloudflare_image_model
        url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
        async with httpx.AsyncClient(timeout=120) as client:
            res = await client.post(
                url,
                headers={"Authorization": f"Bearer {settings.cloudflare_api_token}"},
                json={"prompt": prompt[:500], "width": width, "height": height},
            )
            if res.status_code == 429:
                raise AIServiceError("Cloudflare rate limited", status_code=429)
            if res.status_code >= 400:
                raise AIServiceError(f"Cloudflare error {res.status_code}: {res.text[:200]}")
            data = res.json()
        result = data.get("result") or {}
        if "image" in result:
            import base64

            raw = base64.b64decode(result["image"])
            return ImageGenerateResult(
                image_bytes=raw,
                mime_type="image/png",
                provider=self.name,
                model=model,
                prompt_used=prompt,
            )
        raise AIServiceError("Cloudflare returned no image")
