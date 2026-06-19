"""Asset storage: local mock, Cloudinary, or S3."""

from __future__ import annotations

import hashlib
import logging
import mimetypes
import re
from pathlib import Path
from typing import Literal

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

StorageProvider = Literal["mock", "cloudinary", "s3"]

UPLOAD_ROOT = Path(__file__).resolve().parent.parent.parent / "uploads"


class StorageError(Exception):
    pass


def _provider() -> StorageProvider:
    p = (getattr(settings, "storage_provider", None) or "mock").lower()
    if p in ("mock", "cloudinary", "s3"):
        return p  # type: ignore[return-value]
    return "mock"


def _safe_filename(name: str) -> str:
    base = re.sub(r"[^\w.\-]", "_", name or "file")[:120]
    return base or "file"


def _guess_type(mime: str, filename: str) -> str:
    if mime.startswith("video/"):
        return "video"
    if mime.startswith("image/"):
        return "image"
    ext = Path(filename).suffix.lower()
    if ext in (".mp4", ".mov", ".webm"):
        return "video"
    if ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"):
        return "image"
    return "doc"


async def upload_bytes(
    *,
    client_id: str,
    filename: str,
    content: bytes,
    mime_type: str = "application/octet-stream",
    folder: str = "general",
) -> tuple[str, str]:
    """Upload file; returns (public_url, storage_key)."""
    provider = _provider()
    safe = _safe_filename(filename)
    asset_type = _guess_type(mime_type, safe)

    if provider == "cloudinary" and settings.cloudinary_cloud_name:
        return await _upload_cloudinary(
            content=content, filename=safe, mime_type=mime_type, folder=f"{client_id}/{folder}"
        ), f"cloudinary:{folder}/{safe}"

    if provider == "s3" and settings.aws_s3_bucket:
        key = f"{client_id}/{folder}/{safe}"
        try:
            url = await _upload_s3(content=content, key=key, mime_type=mime_type)
            return url, key
        except StorageError as exc:
            logger.warning("S3 upload failed, using local storage fallback: %s", exc)
            return _upload_mock(client_id=client_id, filename=safe, content=content), f"mock-fallback:{key}"

    return _upload_mock(client_id=client_id, filename=safe, content=content), f"mock:{client_id}/{safe}"


def _upload_mock(*, client_id: str, filename: str, content: bytes) -> str:
    dest_dir = UPLOAD_ROOT / client_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / filename
    if dest.exists():
        stem = dest.stem
        suffix = dest.suffix
        h = hashlib.md5(content[:4096]).hexdigest()[:8]
        dest = dest_dir / f"{stem}_{h}{suffix}"
    dest.write_bytes(content)
    base = settings.api_base_url.rstrip("/")
    return f"{base}/api/public/media/{client_id}/{dest.name}"


async def _upload_cloudinary(
    *, content: bytes, filename: str, mime_type: str, folder: str
) -> str:
    cloud = settings.cloudinary_cloud_name
    preset = settings.cloudinary_upload_preset
    if not cloud:
        raise StorageError("CLOUDINARY_CLOUD_NAME not configured")

    url = f"https://api.cloudinary.com/v1_1/{cloud}/auto/upload"
    data: dict[str, str] = {"folder": folder}
    if preset:
        data["upload_preset"] = preset
    elif settings.cloudinary_api_key and settings.cloudinary_api_secret:
        import time

        ts = str(int(time.time()))
        to_sign = f"folder={folder}&timestamp={ts}{settings.cloudinary_api_secret}"
        sig = hashlib.sha1(to_sign.encode()).hexdigest()
        data.update(
            {
                "api_key": settings.cloudinary_api_key,
                "timestamp": ts,
                "signature": sig,
            }
        )
    else:
        raise StorageError("Cloudinary upload_preset or API secret required")

    async with httpx.AsyncClient(timeout=120) as client:
        res = await client.post(
            url,
            data=data,
            files={"file": (filename, content, mime_type)},
        )
    if res.status_code >= 400:
        raise StorageError(res.text[:400])
    return res.json().get("secure_url") or res.json().get("url", "")


async def _upload_s3(*, content: bytes, key: str, mime_type: str) -> str:
    try:
        import boto3
        from botocore.exceptions import ClientError
    except ImportError as exc:
        raise StorageError("boto3 required for S3 storage") from exc

    bucket = settings.aws_s3_bucket
    region = settings.aws_region or "ap-south-1"
    client = boto3.client(
        "s3",
        region_name=region,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key or None,
    )
    try:
        client.put_object(
            Bucket=bucket,
            Key=key,
            Body=content,
            ContentType=mime_type,
        )
    except ClientError as exc:
        raise StorageError(str(exc)) from exc

    if settings.aws_s3_public_base_url:
        return f"{settings.aws_s3_public_base_url.rstrip('/')}/{key}"
    return f"https://{bucket}.s3.{region}.amazonaws.com/{key}"


def thumbnail_url_for(*, url: str, mime_type: str, provider: StorageProvider | None = None) -> str:
    """Best-effort thumbnail URL for grid previews."""
    if not mime_type.startswith("image/"):
        return ""
    p = provider or _provider()
    if p == "cloudinary" and "cloudinary.com" in url and "/upload/" in url:
        return url.replace("/upload/", "/upload/c_fill,w_240,h_240/", 1)
    return url


def mime_from_filename(filename: str) -> str:
    mt, _ = mimetypes.guess_type(filename)
    return mt or "application/octet-stream"
