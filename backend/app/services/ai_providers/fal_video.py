"""Fal.ai video generation."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

import httpx

from app.config import settings
from app.services.ai_service import AIServiceError


@dataclass
class VideoGenerateResult:
    video_bytes: bytes
    mime_type: str
    provider: str
    model: str
    prompt_used: str
    meta: dict = field(default_factory=dict)


class FalVideoProvider:
    name = "fal"

    def is_available(self) -> bool:
        return settings.fal_configured()

    async def generate_video(
        self,
        prompt: str,
        *,
        duration: int = 5,
        aspect_ratio: str = "16:9",
    ) -> VideoGenerateResult:
        if not self.is_available():
            raise AIServiceError("Fal.ai not configured — set FAL_API_KEY", status_code=503)

        model = settings.fal_video_model
        headers = {"Authorization": f"Key {settings.fal_api_key}"}
        payload = {
            "prompt": prompt[:1000],
            "duration": max(3, min(duration, 10)),
            "aspect_ratio": aspect_ratio,
        }

        async with httpx.AsyncClient(timeout=300) as client:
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
            for _ in range(120):
                await asyncio.sleep(3)
                poll = await client.get(status_url, headers=headers)
                if poll.status_code >= 400:
                    continue
                data = poll.json()
                if data.get("status") == "COMPLETED":
                    result = data.get("response") or data
                    break
                if data.get("status") in ("FAILED", "CANCELLED"):
                    raise AIServiceError(f"Fal.ai video failed: {data.get('error', 'unknown')}")
            else:
                raise AIServiceError("Fal.ai timed out waiting for video", status_code=504)

            video = result.get("video") or {}
            video_url = video.get("url") if isinstance(video, dict) else result.get("video_url")
            if not video_url:
                raise AIServiceError("Fal.ai returned no video URL")

            vid_res = await client.get(video_url)
            if vid_res.status_code >= 400 or len(vid_res.content) < 5000:
                raise AIServiceError("Fal.ai video download failed")

        mime = vid_res.headers.get("content-type", "video/mp4").split(";")[0]
        return VideoGenerateResult(
            video_bytes=vid_res.content,
            mime_type=mime,
            provider=self.name,
            model=model,
            prompt_used=prompt,
        )
