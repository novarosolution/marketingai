"""Client-aware video generation — Cloudflare / Fal.ai → asset library."""

from __future__ import annotations

import random
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.ai_service import AIServiceError
from app.services.ai_providers.cloudflare_video import CloudflareVideoProvider
from app.services.ai_providers.fal_video import FalVideoProvider
from app.services.storage import thumbnail_url_for, upload_bytes
from app.services.studio_service import _save_history
from app.utils.crud import parse_object_id


async def generate_video_with_fallback(
    prompt: str,
    *,
    duration: int = 5,
    aspect_ratio: str = "16:9",
) -> tuple[Any, list[dict[str, object]]]:
    attempts: list[dict[str, object]] = []
    last_err: AIServiceError | None = None
    for cls in (CloudflareVideoProvider, FalVideoProvider):
        provider = cls()
        if not provider.is_available():
            attempts.append({"provider": provider.name, "ok": False, "skipped": True})
            continue
        try:
            result = await provider.generate_video(
                prompt, duration=duration, aspect_ratio=aspect_ratio
            )
            attempts.append({"provider": provider.name, "ok": True, "model": result.model})
            result.meta["attempts"] = attempts
            return result, attempts
        except AIServiceError as exc:
            attempts.append({"provider": provider.name, "ok": False, "error": str(exc)[:200]})
            last_err = exc
    summary = "; ".join(f"{a['provider']}: {a.get('error', 'failed')}" for a in attempts if not a.get("ok"))
    raise AIServiceError(
        f"Video generation failed. {summary}",
        status_code=last_err.status_code if last_err else 502,
    ) from last_err


async def generate_client_video(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    prompt: str,
    team_id,
    user_id=None,
    duration: int = 5,
    aspect_ratio: str = "16:9",
    folder: str = "ai-generated",
) -> dict[str, Any]:
    video_result, attempts = await generate_video_with_fallback(
        prompt, duration=duration, aspect_ratio=aspect_ratio
    )

    ext = "mp4" if "mp4" in video_result.mime_type else "webm"
    filename = f"ai-video-{utc_now().strftime('%Y%m%d-%H%M%S')}-{random.randint(100, 999)}.{ext}"
    url, _key = await upload_bytes(
        client_id=client_id,
        filename=filename,
        content=video_result.video_bytes,
        mime_type=video_result.mime_type,
        folder=folder,
    )
    thumb = thumbnail_url_for(url=url, mime_type=video_result.mime_type)

    doc = {
        "clientId": parse_object_id(client_id),
        "type": "video",
        "url": url,
        "thumbnailUrl": thumb,
        "name": filename,
        "tags": ["ai-generated", "video"],
        "folder": folder,
        "mimeType": video_result.mime_type,
        "sizeBytes": len(video_result.video_bytes),
        "aiVideoPrompt": prompt,
        "aiVideoProvider": video_result.provider,
        "createdAt": utc_now(),
    }
    insert = await db.assets.insert_one(doc)
    asset_id = str(insert.inserted_id)

    hist = await _save_history(
        db,
        client_id=client_id,
        user_id=user_id,
        kind="video",
        content_type="video",
        input_data={"prompt": prompt, "duration": duration, "aspectRatio": aspect_ratio},
        output_data={
            "assetId": asset_id,
            "url": url,
            "provider": video_result.provider,
            "model": video_result.model,
            "attempts": attempts,
        },
    )

    return {
        "assetId": asset_id,
        "url": url,
        "thumbnailUrl": thumb,
        "videoProvider": video_result.provider,
        "providerAttempts": attempts,
        "historyId": str(hist.inserted_id),
    }
