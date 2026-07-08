"""Client-aware image generation — prompt, render, caption, variations."""

from __future__ import annotations

import random
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.ai_cascade import cascade_generate_json
from app.services.ai_client_context import ROLE_STUDIO, build_client_system, prepare_client_ai
from app.services.ai_providers.registry import generate_image_with_fallback
from app.services.ai_settings_service import log_model_call
from app.services.brand_context import format_brand_context, get_brand_kit
from app.services.image_postprocess import (
    append_style_to_prompt,
    apply_brand_overlay,
    convert_image_format,
    upscale_image,
)
from app.services.storage import thumbnail_url_for, upload_bytes
from app.services.studio_service import ASPECT_PRESETS, STYLE_SUFFIXES, _save_history
from app.utils.crud import parse_object_id

IMAGE_PROMPT_RULES = """
Write a detailed image generation prompt for the client's brand.
Use brand colors (hex), visual style, mood, and voice from the brand kit when provided.
Include subject, composition, lighting, and camera/style cues. No text overlays unless requested.
Output JSON only:
{"prompt":"...","negativePrompt":"optional things to avoid"}
"""

REVIEW_RULES = """
Review the generated image brief against the original request and brand profile.
Output JSON only:
{"caption":"social-ready caption","altText":"accessible alt text","tags":["tag1"],"qualityNotes":"brief review for the team"}
"""

CAPTION_RULES = REVIEW_RULES  # alias for tests/imports


async def _craft_prompt(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    brief: str,
    team_id,
    user_id=None,
    skip_enhance: bool = False,
    style: str = "",
) -> tuple[str, str, dict]:
    if skip_enhance and len(brief) > 40:
        return brief, "", {}

    pkg = await prepare_client_ai(db, client_id)
    system = build_client_system(ROLE_STUDIO, pkg)
    kit = await get_brand_kit(db, client_id)
    brand_block = format_brand_context(kit)
    prompt_data, prompt_trace = await cascade_generate_json(
        db,
        f"Brief: {brief}\nStyle: {style or 'on-brand'}\n{brand_block}\n\nCraft an on-brand image generation prompt.",
        system=f"{system}\n\n{IMAGE_PROMPT_RULES}",
        max_tokens=600,
        feature="image_gen",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    return (
        prompt_data.get("prompt") or brief,
        prompt_data.get("negativePrompt", ""),
        prompt_trace,
    )


async def _save_image_asset(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    image_bytes: bytes,
    mime_type: str,
    image_prompt: str,
    provider: str,
    caption: str,
    alt_text: str,
    tags: list[str],
    folder: str,
    seed: int | None = None,
) -> dict[str, Any]:
    ext = "png" if "png" in mime_type else "jpg"
    filename = f"ai-{utc_now().strftime('%Y%m%d-%H%M%S')}-{random.randint(100,999)}.{ext}"
    url, _key = await upload_bytes(
        client_id=client_id,
        filename=filename,
        content=image_bytes,
        mime_type=mime_type,
        folder=folder,
    )
    thumb = thumbnail_url_for(url=url, mime_type=mime_type)
    doc = {
        "clientId": parse_object_id(client_id),
        "type": "image",
        "url": url,
        "thumbnailUrl": thumb,
        "name": filename,
        "tags": tags[:8],
        "folder": folder,
        "mimeType": mime_type,
        "sizeBytes": len(image_bytes),
        "visionDescription": alt_text,
        "visionAnalyzedAt": utc_now(),
        "aiCaption": caption,
        "aiImagePrompt": image_prompt,
        "aiImageProvider": provider,
        "aiImageSeed": seed,
        "createdAt": utc_now(),
    }
    result = await db.assets.insert_one(doc)
    return {
        "assetId": str(result.inserted_id),
        "url": url,
        "thumbnailUrl": thumb,
        "caption": caption,
        "altText": alt_text,
        "seed": seed,
    }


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
    negative_prompt: str = "",
    style: str = "",
    seed: int | None = None,
    variation_count: int = 1,
    brand_overlay: bool = False,
    skip_enhance: bool = False,
    upscale: bool = False,
    premium: bool = False,
) -> dict[str, Any]:
    """Text models craft prompt → provider chain renders → caption/review → asset library."""
    pkg = await prepare_client_ai(db, client_id)
    system = build_client_system(ROLE_STUDIO, pkg)

    image_prompt, neg_from_ai, prompt_trace = await _craft_prompt(
        db,
        client_id=client_id,
        brief=brief,
        team_id=team_id,
        user_id=user_id,
        skip_enhance=skip_enhance,
        style=style,
    )
    neg = negative_prompt or neg_from_ai
    image_prompt = append_style_to_prompt(image_prompt, style, STYLE_SUFFIXES)

    images: list[dict[str, Any]] = []
    all_attempts: list[dict] = []
    provider_used = ""

    count = max(1, min(4, variation_count))
    for i in range(count):
        use_seed = seed if seed is not None else random.randint(1, 999999)
        if i > 0 and seed is not None:
            use_seed = seed + i

        image_result = await generate_image_with_fallback(
            image_prompt,
            width=width,
            height=height,
            seed=use_seed,
            negative_prompt=neg,
            premium=premium,
        )
        provider_used = image_result.provider
        all_attempts = image_result.meta.get("attempts", [])

        image_bytes = image_result.image_bytes
        if upscale:
            try:
                image_bytes = upscale_image(image_bytes, scale=1.5)
            except RuntimeError:
                pass
        if brand_overlay:
            kit = await get_brand_kit(db, client_id)
            color = "#1a365d"
            if kit and kit.get("colors"):
                color = kit["colors"][0].get("hex", color)
            try:
                image_bytes = apply_brand_overlay(image_bytes, brand_color=color)
            except RuntimeError:
                pass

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

        caption_raw, caption_trace = await cascade_generate_json(
            db,
            f"Original brief: {brief}\nImage prompt used: {image_prompt}\nProvider: {image_result.provider}\n"
            f"Review the result conceptually and write caption + alt text.",
            system=f"{system}\n\n{REVIEW_RULES}",
            max_tokens=500,
            feature="image_gen",
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
        )
        if isinstance(caption_raw, dict):
            caption_data = caption_raw
        else:
            caption_data = {"caption": str(caption_raw), "altText": "", "tags": []}
        tags = caption_data.get("tags") or []
        if isinstance(tags, str):
            tags = [tags]

        saved = await _save_image_asset(
            db,
            client_id=client_id,
            image_bytes=image_bytes,
            mime_type=image_result.mime_type,
            image_prompt=image_prompt,
            provider=image_result.provider,
            caption=caption_data.get("caption", ""),
            alt_text=caption_data.get("altText", ""),
            tags=[str(t) for t in tags],
            folder=folder,
            seed=use_seed,
        )
        images.append(saved)

    primary = images[0]
    result = {
        "assetId": primary["assetId"],
        "url": primary["url"],
        "thumbnailUrl": primary["thumbnailUrl"],
        "caption": primary["caption"],
        "altText": primary["altText"],
        "imagePrompt": image_prompt,
        "negativePrompt": neg,
        "imageProvider": provider_used,
        "providerAttempts": all_attempts,
        "images": images,
        "premium": premium,
        "trace": {
            **prompt_trace,
            **caption_trace,
            "imageProvider": provider_used,
        },
        "contextUsed": pkg.context_used,
    }

    hist_payload = {
        **{k: v for k, v in result.items() if k != "contextUsed"},
        "contextUsed": pkg.context_used.model_dump(by_alias=True, mode="json") if pkg.context_used else None,
    }
    hist = await _save_history(
        db,
        client_id=client_id,
        user_id=user_id,
        kind="image",
        content_type="image",
        input_data={"brief": brief, "style": style, "width": width, "height": height},
        output_data=hist_payload,
    )
    result["historyId"] = str(hist.inserted_id)
    return result


async def download_image_bytes(
    db: AsyncIOMotorDatabase,
    asset_id: str,
    fmt: str = "png",
    resolution_scale: float = 1.0,
) -> tuple[bytes, str]:
    """Fetch asset and convert format for download."""
    import httpx

    from app.utils.crud import get_doc_or_404

    asset = await get_doc_or_404(db.assets, asset_id)
    url = asset.get("url", "")
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
        res = await client.get(url)
        res.raise_for_status()
        raw = res.content
    if resolution_scale > 1.0:
        try:
            raw = upscale_image(raw, scale=resolution_scale)
        except RuntimeError:
            pass
    try:
        converted = convert_image_format(raw, fmt)
    except RuntimeError:
        converted = raw
    mime = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}.get(fmt, "image/png")
    return converted, mime


async def upscale_and_save_asset(
    db: AsyncIOMotorDatabase,
    *,
    asset_id: str,
    client_id: str,
    team_id,
    user_id=None,
    scale: float = 2.0,
) -> dict[str, Any]:
    """Upscale an existing asset and save HD copy to the library."""
    data, _mime = await download_image_bytes(db, asset_id, fmt="png", resolution_scale=scale)
    from app.utils.crud import get_doc_or_404

    original = await get_doc_or_404(db.assets, asset_id)
    saved = await _save_image_asset(
        db,
        client_id=client_id,
        image_bytes=data,
        mime_type="image/png",
        image_prompt=original.get("aiImagePrompt", ""),
        provider=f"{original.get('aiImageProvider', 'unknown')}+upscale",
        caption=original.get("aiCaption", ""),
        alt_text=original.get("visionDescription", ""),
        tags=list(original.get("tags") or []),
        folder=original.get("folder", "ai-generated"),
        seed=original.get("aiImageSeed"),
    )
    saved["upscaledFrom"] = asset_id
    saved["scale"] = scale
    return saved


def resolve_dimensions(aspect: str | None, width: int | None, height: int | None) -> tuple[int, int]:
    if aspect and aspect in ASPECT_PRESETS:
        return ASPECT_PRESETS[aspect]
    return width or 1024, height or 1024
