"""Fal.ai image generation (Flux, etc.)."""

from __future__ import annotations

import asyncio

import httpx

from app.config import settings
from app.services.ai_providers.base import ImageGenerateResult, ImageProvider
from app.services.ai_service import AIServiceError


class FalImageProvider(ImageProvider):
    name = "fal"

    def is_available(self) -> bool:
        return settings.fal_configured()

    async def generate_image(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        **kwargs: object,
    ) -> ImageGenerateResult:
        if not self.is_available():
            raise AIServiceError("Fal.ai not configured — set FAL_API_KEY", status_code=503)

        model = settings.fal_image_model
        headers = {"Authorization": f"Key {settings.fal_api_key}"}
        payload = {
            "prompt": prompt[:1000],
            "image_size": {"width": width, "height": height},
        }

        async with httpx.AsyncClient(timeout=180) as client:
            res = await client.post(f"https://queue.fal.run/{model}", headers=headers, json=payload)
            if res.status_code == 401:
                raise AIServiceError("Fal.ai API key invalid", status_code=401)
            if res.status_code >= 400:
                raise AIServiceError(f"Fal.ai error {res.status_code}: {res.text[:200]}")

            job = res.json()
            status_url = job.get("status_url") or job.get("response_url")
            if not status_url:
                raise AIServiceError("Fal.ai returned no status URL", status_code=502)

            result: dict = {}
            for _ in range(90):
                await asyncio.sleep(2)
                poll = await client.get(status_url, headers=headers)
                if poll.status_code >= 400:
                    continue
                data = poll.json()
                if data.get("status") == "COMPLETED":
                    result = data.get("response") or data
                    break
                if data.get("status") in ("FAILED", "CANCELLED"):
                    raise AIServiceError(f"Fal.ai job failed: {data.get('error', 'unknown')}")
            else:
                raise AIServiceError("Fal.ai timed out waiting for image", status_code=504)

            images = result.get("images") or []
            if not images:
                raise AIServiceError("Fal.ai returned no images")
            image_url = images[0].get("url") if isinstance(images[0], dict) else str(images[0])
            img_res = await client.get(image_url)
            if img_res.status_code >= 400 or len(img_res.content) < 1000:
                raise AIServiceError("Fal.ai image download failed")

        mime = img_res.headers.get("content-type", "image/jpeg").split(";")[0]
        return ImageGenerateResult(
            image_bytes=img_res.content,
            mime_type=mime,
            provider=self.name,
            model=model,
            prompt_used=prompt,
        )
