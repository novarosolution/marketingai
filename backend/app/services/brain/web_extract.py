"""Fetch and extract readable text from web pages."""

from __future__ import annotations

import logging
import re
from html import unescape

import httpx

logger = logging.getLogger(__name__)

_STRIP_TAGS = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.I | re.S)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


async def fetch_page_text(url: str, *, max_chars: int = 6000, timeout: float = 15.0) -> str:
    """Download URL and return plain text excerpt."""
    if not url or not url.startswith(("http://", "https://")):
        return ""
    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": "NovaroBrainResearch/1.0 (+https://novaro.ai)"},
        ) as client:
            res = await client.get(url)
            if res.status_code >= 400:
                logger.debug("Fetch %s status %s", url, res.status_code)
                return ""
            content_type = (res.headers.get("content-type") or "").lower()
            if "html" not in content_type and "text" not in content_type:
                return ""
            return html_to_text(res.text, max_chars=max_chars)
    except Exception as exc:
        logger.debug("Fetch failed %s: %s", url, exc)
        return ""


def html_to_text(html: str, *, max_chars: int = 6000) -> str:
    cleaned = _STRIP_TAGS.sub(" ", html)
    text = _TAG_RE.sub(" ", cleaned)
    text = unescape(text)
    text = _WS_RE.sub(" ", text).strip()
    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0] + "…"
    return text
