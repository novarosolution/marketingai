"""On-page SEO audit."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx

from app.models.gbp_profile import SeoAuditIssue, SeoAuditResponse


class _MetaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.in_title = False
        self.meta_description = ""
        self.h1_count = 0
        self.in_h1 = False
        self.has_viewport = False
        self.has_canonical = False
        self.img_count = 0
        self.img_alt_missing = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "meta":
            name = (attr.get("name") or "").lower()
            if name == "description":
                self.meta_description = attr.get("content") or ""
            if name == "viewport":
                self.has_viewport = True
        elif tag == "link" and (attr.get("rel") or "").lower() == "canonical":
            self.has_canonical = True
        elif tag == "h1":
            self.h1_count += 1
            self.in_h1 = True
        elif tag == "img":
            self.img_count += 1
            if not attr.get("alt"):
                self.img_alt_missing += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        elif tag == "h1":
            self.in_h1 = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data


async def audit_url(url: str) -> SeoAuditResponse:
    parsed = urlparse(url)
    if not parsed.scheme:
        url = f"https://{url}"

    issues: list[SeoAuditIssue] = []
    score = 100

    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            res = await client.get(url, headers={"User-Agent": "NovaroSEOAudit/1.0"})
        html = res.text[:500_000]
        status = res.status_code
    except httpx.HTTPError as exc:
        return SeoAuditResponse(
            url=url,
            score=0,
            issues=[SeoAuditIssue(severity="error", message=f"Could not fetch: {exc}")],
        )

    if status >= 400:
        issues.append(SeoAuditIssue(severity="error", message=f"HTTP {status}"))
        score -= 40

    parser = _MetaParser()
    try:
        parser.feed(html)
    except Exception:
        issues.append(SeoAuditIssue(severity="warn", message="HTML parse issues"))

    title = parser.title.strip()
    meta = parser.meta_description.strip()

    if not title:
        issues.append(SeoAuditIssue(severity="error", message="Missing <title>"))
        score -= 15
    elif len(title) < 30 or len(title) > 60:
        issues.append(
            SeoAuditIssue(
                severity="warn",
                message=f"Title length {len(title)} (ideal 30–60 chars)",
            )
        )
        score -= 5

    if not meta:
        issues.append(SeoAuditIssue(severity="error", message="Missing meta description"))
        score -= 15
    elif len(meta) < 70 or len(meta) > 160:
        issues.append(
            SeoAuditIssue(
                severity="warn",
                message=f"Meta description length {len(meta)} (ideal 70–160)",
            )
        )
        score -= 5

    if parser.h1_count == 0:
        issues.append(SeoAuditIssue(severity="error", message="No H1 found"))
        score -= 10
    elif parser.h1_count > 1:
        issues.append(
            SeoAuditIssue(severity="warn", message=f"Multiple H1 tags ({parser.h1_count})")
        )
        score -= 5

    if not parser.has_viewport:
        issues.append(SeoAuditIssue(severity="warn", message="Missing viewport meta tag"))
        score -= 5

    if parser.img_alt_missing:
        issues.append(
            SeoAuditIssue(
                severity="warn",
                message=f"{parser.img_alt_missing} images missing alt text",
            )
        )
        score -= min(10, parser.img_alt_missing * 2)

    word_count = len(re.findall(r"\w+", re.sub(r"<[^>]+>", " ", html)))
    if word_count < 300:
        issues.append(
            SeoAuditIssue(severity="warn", message=f"Thin content (~{word_count} words)")
        )
        score -= 8

    score = max(0, min(100, score))
    return SeoAuditResponse(
        url=url,
        score=score,
        title=title,
        metaDescription=meta,
        h1Count=parser.h1_count,
        issues=issues,
        checks={
            "statusCode": status,
            "wordCount": word_count,
            "hasCanonical": parser.has_canonical,
            "imageCount": parser.img_count,
        },
    )
