"""Fetch and extract readable text from a public website for AI onboarding."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._chunks: list[str] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            text = data.strip()
            if text:
                self._chunks.append(text)

    def text(self) -> str:
        joined = " ".join(self._chunks)
        joined = re.sub(r"\s+", " ", joined)
        return joined[:12_000]


async def fetch_website_text(url: str) -> tuple[str, str]:
    """Return (normalized_url, plain_text_excerpt)."""
    parsed = urlparse(url.strip())
    if not parsed.scheme:
        url = f"https://{url.strip()}"

    async with httpx.AsyncClient(timeout=25, follow_redirects=True) as client:
        res = await client.get(url, headers={"User-Agent": "NovaroClientSetup/1.0"})
        res.raise_for_status()
        html = res.text[:400_000]

    parser = _TextExtractor()
    parser.feed(html)
    return url, parser.text()
