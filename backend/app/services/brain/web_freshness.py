"""Freshness rules for web research — time-sensitive facts expire sooner."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from app.models.common import utc_now

# Default cache / Brain TTL
EVERGREEN_DAYS = 30
STANDARD_WEB_DAYS = 7
TIME_SENSITIVE_DAYS = 2

_TIME_SENSITIVE_MARKERS = (
    "latest",
    "current",
    "today",
    "this week",
    "this month",
    "this year",
    "2024",
    "2025",
    "2026",
    "2027",
    "recent",
    "now",
    "breaking",
    "news",
    "trend",
    "trends",
    "update",
    "updated",
    "price",
    "pricing",
    "rate",
    "rates",
    "stock",
    "launch",
    "announced",
    "just released",
    "as of",
)

_EVERGREEN_MARKERS = (
    "what is",
    "define",
    "definition",
    "how to",
    "best practice",
    "guide",
    "tutorial",
    "evergreen",
)


def is_time_sensitive(query: str) -> bool:
    lower = query.strip().lower()
    if any(m in lower for m in _EVERGREEN_MARKERS):
        return False
    if any(m in lower for m in _TIME_SENSITIVE_MARKERS):
        return True
    if re.search(r"\b20[2-3][0-9]\b", lower):
        return True
    return False


def freshness_ttl_days(query: str) -> int:
    if is_time_sensitive(query):
        return TIME_SENSITIVE_DAYS
    return STANDARD_WEB_DAYS


def fresh_until_for_query(query: str) -> datetime:
    return utc_now() + timedelta(days=freshness_ttl_days(query))


def is_entry_stale(doc: dict) -> bool:
    """True when a Brain web entry should be re-researched."""
    fresh_until = doc.get("freshUntil")
    if fresh_until is None:
        return False
    if isinstance(fresh_until, str):
        try:
            fresh_until = datetime.fromisoformat(fresh_until.replace("Z", "+00:00"))
        except ValueError:
            return True
    return fresh_until < utc_now()
