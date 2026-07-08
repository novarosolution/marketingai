"""Cloudflare Workers AI / AI Gateway video generation."""

from __future__ import annotations

import asyncio

import httpx

from app.config import settings
from app.services.ai_providers.fal_video import VideoGenerateResult
from app.services.ai_service import AIServiceError


class CloudflareVideoProvider:
    name = "cloudflare"

    def is_available(self) -> bool:
        return settings.cloudflare_ai_configured()

    async def generate_video(
        self,
        prompt: str,
        *,
        duration: int = 5,
        aspect_ratio: str = "16:9",
    ) -> VideoGenerateResult:
        if not self.is_available():
            raise AIServiceError("Cloudflare AI not configured", status_code=503)

        model = settings.cloudflare_video_model
        account = settings.cloudflare_account_id
        gateway = settings.cloudflare_ai_gateway_id or "default"
        headers = {
            "Authorization": f"Bearer {settings.cloudflare_api_token}",
            "cf-aig-authorization": f"Bearer {settings.cloudflare_api_token}",
            "Content-Type": "application/json",
        }

        # Catalog models (pruna/p-video) use AI Gateway; @cf/ models use Workers AI run API.
        if model.startswith("@cf/"):

            def _run() -> httpx.Response:
                import httpx as sync_httpx

                url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run"
                return sync_httpx.post(
                    url,
                    headers={"Authorization": f"Bearer {settings.cloudflare_api_token}"},
                    json={
                        "model": model,
                        "prompt": prompt[:1000],
                        "duration": duration,
                        "aspect_ratio": aspect_ratio,
                    },
                    timeout=300,
                )

            res = await asyncio.to_thread(_run)
        else:
            catalog_model = model.removeprefix("@cf/")
            url = f"https://gateway.ai.cloudflare.com/v1/{account}/{gateway}/{catalog_model}"
            async with httpx.AsyncClient(timeout=300) as client:
                res = await client.post(
                    url,
                    headers=headers,
                    json={
                        "input": {
                            "prompt": prompt[:1000],
                            "duration": duration,
                            "aspect_ratio": aspect_ratio,
                        }
                    },
                )

        if res.status_code == 401:
            raise AIServiceError(
                "Cloudflare API token invalid — create a Workers AI token in Cloudflare dashboard",
                status_code=401,
            )
        if res.status_code >= 400:
            raise AIServiceError(f"Cloudflare video error {res.status_code}: {res.text[:200]}")

        content_type = res.headers.get("content-type", "")
        if "video" in content_type or res.content[:4] == b"\x00\x00\x00":
            return VideoGenerateResult(
                video_bytes=res.content,
                mime_type=content_type.split(";")[0] or "video/mp4",
                provider=self.name,
                model=model,
                prompt_used=prompt,
            )

        data = res.json() if content_type.startswith("application/json") else {}
        result = data.get("result") or data.get("response") or data
        video_url = None
        if isinstance(result, dict):
            video_url = (
                result.get("video_url")
                or (result.get("video") or {}).get("url")
                or (result.get("output") or {}).get("url")
            )
        if not video_url:
            raise AIServiceError("Cloudflare returned no video data")

        async with httpx.AsyncClient(timeout=120) as client:
            vid = await client.get(video_url)
        if vid.status_code >= 400:
            raise AIServiceError("Cloudflare video download failed")

        return VideoGenerateResult(
            video_bytes=vid.content,
            mime_type=vid.headers.get("content-type", "video/mp4").split(";")[0],
            provider=self.name,
            model=model,
            prompt_used=prompt,
        )
