"""Client-aware image generation — Claude prompt + free render + caption."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.ai_cascade import cascade_generate_json
from app.services.ai_client_context import ROLE_STUDIO, build_client_system, prepare_client_ai
from app.services.ai_providers.registry import generate_image_with_fallback
from app.services.ai_settings_service import log_model_call
from app.services.storage import thumbnail_url_for, upload_bytes
from app.utils.crud import parse_object_id

IMAGE_PROMPT_RULES = """
Write a detailed image generation prompt for the client's brand.
Include style, colors from brand palette if known, subject, composition, and mood.
No text overlays in the image unless requested. Output JSON only:
{"prompt":"...","negativePrompt":"optional things to avoid"}
"""

CAPTION_RULES = """
Review the image prompt and brand profile. Write social-ready caption and accessible alt text.
Never claim the image was posted. Output JSON only:
{"caption":"...","altText":"...","tags":["tag1","tag2"]}
"""


async def generate_client_image(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    brief: str,
    team_id,
    user_id=None,
    width: int = 1024,
    height: int = 1024,
    folder: str = "ai-generated",
) -> dict[str, Any]:
    """Claude crafts prompt → free provider renders → Claude caption → asset library."""
    pkg = await prepare_client_ai(db, client_id)
    system = build_client_system(ROLE_STUDIO, pkg)

    prompt_data, prompt_trace = await cascade_generate_json(
        db,
        f"Brief: {brief}\n\nCraft an on-brand image generation prompt.",
        system=f"{system}\n\n{IMAGE_PROMPT_RULES}",
        max_tokens=600,
        feature="image_gen",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    image_prompt = prompt_data.get("prompt") or brief

    image_result = await generate_image_with_fallback(
        image_prompt, width=width, height=height
    )
    await log_model_call(
        db,
        team_id=team_id,
        client_id=client_id,
        feature="image_gen",
        mode="draft+finalize",
        provider=image_result.provider,
        model=image_result.model,
        input_tokens=0,
        output_tokens=0,
        stage="image_render",
        user_id=user_id,
    )

    ext = "png" if "png" in image_result.mime_type else "jpg"
    filename = f"ai-{utc_now().strftime('%Y%m%d-%H%M%S')}.{ext}"
    url, _key = await upload_bytes(
        client_id=client_id,
        filename=filename,
        content=image_result.image_bytes,
        mime_type=image_result.mime_type,
        folder=folder,
    )

    caption_data, caption_trace = await cascade_generate_json(
        db,
        f"Image brief: {brief}\nPrompt used: {image_prompt}\nProvider: {image_result.provider}",
        system=f"{system}\n\n{CAPTION_RULES}",
        max_tokens=500,
        feature="image_gen",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )

    tags = caption_data.get("tags") or []
    if isinstance(tags, str):
        tags = [tags]
    thumb = thumbnail_url_for(url=url, mime_type=image_result.mime_type)
    doc = {
        "clientId": parse_object_id(client_id),
        "type": "image",
        "url": url,
        "thumbnailUrl": thumb,
        "name": filename,
        "tags": [str(t) for t in tags[:8]],
        "folder": folder,
        "mimeType": image_result.mime_type,
        "sizeBytes": len(image_result.image_bytes),
        "visionDescription": caption_data.get("altText", ""),
        "visionAnalyzedAt": utc_now(),
        "aiCaption": caption_data.get("caption", ""),
        "aiImagePrompt": image_prompt,
        "aiImageProvider": image_result.provider,
        "createdAt": utc_now(),
    }
    result = await db.assets.insert_one(doc)

    return {
        "assetId": str(result.inserted_id),
        "url": url,
        "thumbnailUrl": thumb,
        "caption": caption_data.get("caption", ""),
        "altText": caption_data.get("altText", ""),
        "imagePrompt": image_prompt,
        "imageProvider": image_result.provider,
        "providerAttempts": image_result.meta.get("attempts", []),
        "trace": {
            **prompt_trace,
            **{"imageProvider": image_result.provider, "providerAttempts": image_result.meta.get("attempts", [])},
            **caption_trace,
        },
        "contextUsed": pkg.context_used,
    }
