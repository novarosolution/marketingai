#!/usr/bin/env python3
"""Verify Cloudflare / Fal media API credentials."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncio
import sys

import httpx

from app.config import settings


async def check_cloudflare() -> bool:
    if not settings.cloudflare_ai_configured():
        print("Cloudflare: not configured (set CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_TOKEN)")
        return False
    headers = {"Authorization": f"Bearer {settings.cloudflare_api_token}"}
    async with httpx.AsyncClient(timeout=30) as client:
        verify = await client.get(
            "https://api.cloudflare.com/client/v4/user/tokens/verify",
            headers=headers,
        )
        ok = verify.status_code == 200 and verify.json().get("success")
        print(f"Cloudflare token verify: {'OK' if ok else 'FAILED'} ({verify.status_code})")
        if not ok:
            print("  → Create a Workers AI API token at https://dash.cloudflare.com/profile/api-tokens")
            return False
        return True


async def check_fal() -> bool:
    if not settings.fal_configured():
        print("Fal.ai: not configured (optional — set FAL_API_KEY)")
        return False
    headers = {"Authorization": f"Key {settings.fal_api_key}"}
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.get("https://api.fal.ai/v1/models?limit=1", headers=headers)
        ok = res.status_code == 200
        print(f"Fal.ai API: {'OK' if ok else 'FAILED'} ({res.status_code})")
        return ok


async def main() -> int:
    cf = await check_cloudflare()
    fal = await check_fal()
    if cf or fal:
        print("\nMedia generation ready.")
        return 0
    print("\nNo valid media API keys. Images still work via Pollinations (free, no key).")
    return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
