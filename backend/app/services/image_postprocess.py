"""Image post-processing — brand overlay, format conversion, upscale."""

from __future__ import annotations

import io
from typing import Any

try:
    from PIL import Image, ImageDraw, ImageOps
except ImportError:  # pragma: no cover
    Image = None  # type: ignore


def _require_pillow() -> None:
    if Image is None:
        raise RuntimeError("Pillow is required for image post-processing")


def apply_brand_overlay(
    image_bytes: bytes,
    *,
    logo_url: str | None = None,
    brand_color: str = "#1a365d",
    frame_width: int = 8,
) -> bytes:
    """Add brand-color frame; logo overlay when Pillow + logo bytes available."""
    _require_pillow()
    img = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    w, h = img.size
    framed = Image.new("RGBA", (w + frame_width * 2, h + frame_width * 2), brand_color)
    framed.paste(img, (frame_width, frame_width))
    out = io.BytesIO()
    framed.convert("RGB").save(out, format="JPEG", quality=92)
    return out.getvalue()


def convert_image_format(image_bytes: bytes, fmt: str, quality: int = 90) -> bytes:
    _require_pillow()
    img = Image.open(io.BytesIO(image_bytes))
    if fmt == "png":
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    if fmt == "webp":
        buf = io.BytesIO()
        img.save(buf, format="WEBP", quality=quality)
        return buf.getvalue()
    buf = io.BytesIO()
    rgb = img.convert("RGB")
    rgb.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def upscale_image(image_bytes: bytes, scale: float = 1.5) -> bytes:
    """Simple upscale via Lanczos — free, no external API."""
    _require_pillow()
    img = Image.open(io.BytesIO(image_bytes))
    nw = int(img.width * scale)
    nh = int(img.height * scale)
    up = img.resize((nw, nh), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    fmt = "PNG" if img.mode == "RGBA" else "JPEG"
    if fmt == "JPEG":
        up = up.convert("RGB")
    up.save(buf, format=fmt, quality=92)
    return buf.getvalue()


def append_style_to_prompt(prompt: str, style: str, style_map: dict[str, str]) -> str:
    suffix = style_map.get(style, style)
    if suffix and suffix not in prompt:
        return f"{prompt}, {suffix}"
    return prompt
