#!/usr/bin/env python3
"""Demo: prompt-only + brand-enhanced image generation with download verification."""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bson import ObjectId

from app.services.ai_image import download_image_bytes, generate_client_image
from app.services.ai_providers.registry import build_image_chain, generate_image_with_fallback
from app.services.brand_context import format_brand_context
from tests.fake_mongo import FakeDB


def _fake_png(provider: str):
    from app.services.ai_providers.base import ImageGenerateResult

    png = b"\x89PNG\r\n\x1a\n" + b"x" * 4000
    return ImageGenerateResult(
        image_bytes=png,
        mime_type="image/png",
        provider=provider,
        model=provider,
        prompt_used="demo",
        meta={"attempts": [{"provider": provider, "ok": True}]},
    )


async def demo_prompt_only() -> str:
    """Direct prompt → fallback chain (live Pollinations when network available)."""
    print("\n" + "=" * 60)
    print("DEMO 1 — Prompt only (no brand enhance)")
    print("=" * 60)
    prompt = "Minimalist wellness clinic hero banner, soft teal and white, calm mood, no text"
    chain = [c().name for c in build_image_chain(premium=False)]
    print(f"Fallback chain: {' → '.join(chain)}")
    print(f"Prompt: {prompt[:70]}…")

    try:
        result = await generate_image_with_fallback(prompt, width=512, height=512, seed=42)
        print(f"Rendered via: {result.provider} ({len(result.image_bytes):,} bytes)")
        path = os.path.join(tempfile.gettempdir(), "novaro-demo-prompt.png")
        with open(path, "wb") as f:
            f.write(result.image_bytes)
        print(f"Saved: {path}")
        return path
    except Exception as exc:
        print(f"Live render failed ({exc}) — using mock for download test")
        mock = _fake_png("pollinations")
        path = os.path.join(tempfile.gettempdir(), "novaro-demo-prompt-mock.png")
        with open(path, "wb") as f:
            f.write(mock.image_bytes)
        print(f"Mock saved: {path}")
        return path


async def demo_brand_enhanced(db, client_id: str, team_id) -> dict:
    """Brand kit → text enhance → render → caption → asset save."""
    print("\n" + "=" * 60)
    print("DEMO 2 — Client brand (enhance + generate + caption)")
    print("=" * 60)

    brand_kit = {
        "clientId": ObjectId(client_id),
        "voice": "Warm, trustworthy, professional",
        "colors": [
            {"name": "Primary Teal", "hex": "#0D9488"},
            {"name": "Soft Cream", "hex": "#FEF3C7"},
        ],
    }
    await db.brand_kits.insert_one(brand_kit)
    print(format_brand_context(brand_kit))

    brief = "Instagram post for Sahaj wellness clinic — morning yoga, inviting and calm"
    print(f"Brief: {brief}")

    pkg_mock = MagicMock()
    pkg_mock.context_used = None

    image = _fake_png("pollinations")

    with patch(
        "app.services.ai_image.prepare_client_ai",
        new_callable=AsyncMock,
        return_value=pkg_mock,
    ), patch(
        "app.services.ai_image.cascade_generate_json",
        new_callable=AsyncMock,
        side_effect=[
            (
                {
                    "prompt": (
                        "Photorealistic wellness clinic Instagram image, soft morning light, "
                        "yoga mat in serene studio, palette #0D9488 teal and #FEF3C7 cream, "
                        "calm inviting mood, professional photography"
                    ),
                    "negativePrompt": "text overlay, watermark, cluttered",
                },
                {"finalProvider": "groq", "mode": "draft+finalize"},
            ),
            (
                {
                    "caption": "Start your morning with calm at Sahaj Clinic 🧘",
                    "altText": "Serene yoga studio with morning light and teal accents",
                    "tags": ["wellness", "yoga", "sahaj"],
                },
                {"finalProvider": "groq"},
            ),
        ],
    ), patch(
        "app.services.ai_image.generate_image_with_fallback",
        new_callable=AsyncMock,
        return_value=image,
    ), patch(
        "app.services.ai_image.upload_bytes",
        new_callable=AsyncMock,
        return_value=("https://cdn.example.com/brand-demo.png", "clients/demo/brand-demo.png"),
    ), patch(
        "app.services.ai_image.log_model_call",
        new_callable=AsyncMock,
    ):
        result = await generate_client_image(
            db,
            client_id=client_id,
            brief=brief,
            team_id=team_id,
            skip_enhance=False,
            style="photo",
        )

    print(f"Enhanced prompt: {result['imagePrompt'][:100]}…")
    print(f"Provider: {result['imageProvider']}")
    print(f"Caption: {result['caption']}")
    print(f"Alt: {result['altText']}")
    print(f"Asset ID: {result['assetId']}")
    return result


async def demo_download(db, asset_id: str, raw_path: str) -> None:
    print("\n" + "=" * 60)
    print("DOWNLOAD VERIFICATION")
    print("=" * 60)

    with open(raw_path, "rb") as f:
        png_bytes = f.read()

    mock_resp = MagicMock()
    mock_resp.content = png_bytes
    mock_resp.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient") as client_cls:
        client_cls.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_resp)

        for fmt in ("png", "jpg", "webp"):
            data, mime = await download_image_bytes(db, asset_id, fmt=fmt, resolution_scale=1.0)
            out = os.path.join(tempfile.gettempdir(), f"novaro-download.{fmt}")
            with open(out, "wb") as f:
                f.write(data)
            print(f"  {fmt.upper()}: {len(data):,} bytes → {out} ({mime})")

        hd, _ = await download_image_bytes(db, asset_id, fmt="png", resolution_scale=1.5)
        hd_path = os.path.join(tempfile.gettempdir(), "novaro-download-hd.png")
        with open(hd_path, "wb") as f:
            f.write(hd)
        print(f"  HD 1.5×: {len(hd):,} bytes → {hd_path}")

    if os.path.isfile(raw_path):
        print(f"  Raw prompt render: {os.path.getsize(raw_path):,} bytes at {raw_path}")


async def main() -> None:
    db = FakeDB()
    client_id = str(ObjectId())
    team_id = ObjectId()

    raw_path = await demo_prompt_only()
    brand_result = await demo_brand_enhanced(db, client_id, team_id)
    await demo_download(db, brand_result["assetId"], raw_path)
    print("\nDone — image generation demo complete.")


if __name__ == "__main__":
    asyncio.run(main())
