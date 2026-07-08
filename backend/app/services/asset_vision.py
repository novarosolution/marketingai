"""Claude vision analysis for client assets."""

from __future__ import annotations

import base64
import logging

import httpx

from app.config import settings
from app.models.common import utc_now
from app.services.ai_service import AIServiceError, async_call_claude
from app.services.storage import UPLOAD_ROOT
from app.utils.crud import get_doc_or_404, parse_object_id

logger = logging.getLogger(__name__)

VISION_SYS = """You analyze marketing images for a digital agency knowledge base.
Describe: (1) what the image shows, (2) mood/aesthetic, (3) suggested social captions (2 options),
(4) alt text for accessibility. Be specific to Indian SMB marketing context when relevant.
Keep under 200 words. Plain text only — no markdown headings."""


async def _load_image_bytes(url: str, client_id: str) -> tuple[bytes, str]:
    """Fetch image bytes from mock local storage or remote URL."""
    prefix = f"{settings.api_base_url.rstrip('/')}/api/public/media/{client_id}/"
    if url.startswith(prefix):
        filename = url.split("/")[-1]
        path = UPLOAD_ROOT / client_id / filename
        if path.is_file():
            content = path.read_bytes()
            ext = path.suffix.lower()
            media = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".gif": "image/gif",
                ".webp": "image/webp",
            }.get(ext, "image/jpeg")
            return content, media

    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
        res = await client.get(url)
        if res.status_code >= 400:
            raise AIServiceError(f"Could not fetch image ({res.status_code})", status_code=400)
        media = res.headers.get("content-type", "image/jpeg").split(";")[0]
        return res.content, media


async def analyze_asset_vision(db, asset_id: str) -> dict:
    asset = await get_doc_or_404(db.assets, asset_id)
    if asset.get("type") != "image":
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail="Vision analysis supports images only")

    client_id = str(asset["clientId"])
    url = asset.get("url", "")
    if not url:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail="Asset has no URL")

    try:
        content, media_type = await _load_image_bytes(url, client_id)
    except AIServiceError:
        raise
    except Exception as exc:
        raise AIServiceError(f"Could not load image: {exc}", status_code=400) from exc

    if len(content) > 5 * 1024 * 1024:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail="Image too large for vision analysis (max 5MB)")

    b64 = base64.standard_b64encode(content).decode("ascii")
    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": media_type,
                        "data": b64,
                    },
                },
                {
                    "type": "text",
                    "text": (
                        f"Analyze this image for client marketing. "
                        f"Filename: {asset.get('name', '')}. "
                        f"Tags: {', '.join(asset.get('tags') or []) or 'none'}."
                    ),
                },
            ],
        }
    ]

    from app.services.ai_service import _get_async_client

    try:
        client = _get_async_client()
        response = await client.messages.create(
            model=settings.anthropic_model,
            max_tokens=600,
            system=VISION_SYS,
            messages=messages,
        )
        parts = [b.text for b in response.content if hasattr(b, "text") and b.text]
        description = "\n".join(parts).strip()
    except AIServiceError:
        raise
    except Exception as exc:
        logger.exception("Vision analysis failed")
        raise AIServiceError(str(exc), status_code=502) from exc

    if not description:
        raise AIServiceError("Claude returned empty vision description")

    now = utc_now()
    await db.assets.update_one(
        {"_id": parse_object_id(asset_id)},
        {"$set": {"visionDescription": description, "visionAnalyzedAt": now}},
    )

    return {
        "assetId": asset_id,
        "visionDescription": description,
        "visionAnalyzedAt": now,
    }
