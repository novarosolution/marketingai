"""Hugging Face Inference API — text-to-image (FLUX via wavespeed, etc.)."""

from __future__ import annotations

import asyncio
import io

from app.config import settings
from app.services.ai_providers.base import ImageGenerateResult, ImageProvider
from app.services.ai_service import AIServiceError


def _generate_image_sync(prompt: str, *, model: str, provider: str, api_key: str) -> tuple[bytes, str]:
    from huggingface_hub import InferenceClient

    client = InferenceClient(provider=provider, api_key=api_key)
    image = client.text_to_image(prompt[:500], model=model)
    buf = io.BytesIO()
    fmt = getattr(image, "format", None) or "PNG"
    image.save(buf, format=fmt)
    mime = f"image/{fmt.lower()}"
    return buf.getvalue(), mime


class HuggingFaceProvider(ImageProvider):
    name = "huggingface"

    def is_available(self) -> bool:
        return settings.huggingface_configured()

    async def generate_image(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        **kwargs: object,
    ) -> ImageGenerateResult:
        if not self.is_available():
            raise AIServiceError("Hugging Face not configured (set HF_TOKEN)", status_code=503)

        model = settings.huggingface_image_model
        provider = settings.huggingface_inference_provider or "wavespeed"
        api_key = settings.huggingface_api_key

        try:
            image_bytes, mime_type = await asyncio.to_thread(
                _generate_image_sync,
                prompt,
                model=model,
                provider=provider,
                api_key=api_key,
            )
        except ImportError as exc:
            raise AIServiceError(
                "huggingface_hub package required — pip install huggingface_hub",
                status_code=503,
            ) from exc
        except Exception as exc:
            msg = str(exc)[:200]
            if "429" in msg or "rate" in msg.lower():
                raise AIServiceError("Hugging Face rate limited", status_code=429) from exc
            raise AIServiceError(f"Hugging Face image error: {msg}", status_code=502) from exc

        return ImageGenerateResult(
            image_bytes=image_bytes,
            mime_type=mime_type,
            provider=self.name,
            model=model,
            prompt_used=prompt,
            meta={"inferenceProvider": provider, "width": width, "height": height},
        )
