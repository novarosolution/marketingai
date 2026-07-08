"""AWS Bedrock Titan image generation."""

from __future__ import annotations

import asyncio
import base64
import json
import logging

from app.config import settings
from app.services.ai_providers.bedrock import bedrock_invoke_available, mark_bedrock_access_denied
from app.services.ai_providers.base import ImageGenerateResult, ImageProvider
from app.services.ai_service import AIServiceError

logger = logging.getLogger(__name__)


class BedrockImageProvider(ImageProvider):
    name = "bedrock"

    def is_available(self) -> bool:
        return bedrock_invoke_available() and bool(settings.bedrock_image_model_id)

    async def generate_image(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        **kwargs: object,
    ) -> ImageGenerateResult:
        if not self.is_available():
            raise AIServiceError("Bedrock image not configured", status_code=503)

        body = json.dumps(
            {
                "taskType": "TEXT_IMAGE",
                "textToImageParams": {"text": prompt},
                "imageGenerationConfig": {
                    "numberOfImages": 1,
                    "height": min(max(height, 512), 1408),
                    "width": min(max(width, 512), 1408),
                    "cfgScale": 8.0,
                },
            }
        )

        def _run() -> bytes:
            import boto3

            kwargs: dict = {"region_name": settings.bedrock_region}
            if settings.aws_access_key_id and settings.aws_secret_access_key:
                kwargs["aws_access_key_id"] = settings.aws_access_key_id
                kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
            client = boto3.client("bedrock-runtime", **kwargs)
            response = client.invoke_model(
                modelId=settings.bedrock_image_model_id,
                body=body,
                contentType="application/json",
                accept="application/json",
            )
            payload = json.loads(response["body"].read())
            b64 = payload["images"][0]
            return base64.b64decode(b64)

        try:
            image_bytes = await asyncio.to_thread(_run)
        except Exception as exc:
            err = str(exc)
            if "AccessDeniedException" in err or "not authorized" in err.lower():
                mark_bedrock_access_denied()
                raise AIServiceError(
                    "Bedrock model access not enabled — enable Titan in AWS Bedrock console",
                    status_code=403,
                ) from exc
            logger.warning("Bedrock image failed: %s", exc)
            raise AIServiceError(f"Bedrock image error: {exc}", status_code=502) from exc

        return ImageGenerateResult(
            image_bytes=image_bytes,
            mime_type="image/png",
            provider=self.name,
            model=settings.bedrock_image_model_id,
            prompt_used=prompt,
        )
