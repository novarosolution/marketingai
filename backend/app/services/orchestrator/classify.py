"""Intent classification for the orchestrator — simple/complex + gather routing."""

from __future__ import annotations

import re
from typing import Literal

from app.services.reasoning.classify import classify_question
from app.services.self_knowledge.answers import is_self_knowledge_query

IntentKind = Literal[
    "meta",
    "needs_image",
    "needs_data",
    "needs_fresh_info",
    "simple",
    "complex",
]

_IMAGE_MARKERS = (
    "generate an image",
    "generate image",
    "create an image",
    "create image",
    "make an image",
    "make a picture",
    "design a banner",
    "design a poster",
    "generate a visual",
    "create a visual",
    "image for",
    "picture of",
    "draw a",
    "render a",
)

_FRESH_MARKERS = (
    "latest",
    "current",
    "today",
    "this week",
    "this month",
    "2024",
    "2025",
    "2026",
    "recent trend",
    "recent news",
    "what's new",
    "whats new",
    "up to date",
    "right now",
    "as of",
    "breaking",
)

_DATA_MARKERS = (
    "show me",
    "list ",
    "find my",
    "find ",
    "top ",
    "deals",
    "deal ",
    "contacts",
    "contact ",
    "analytics",
    "metrics",
    "pipeline",
    "at risk",
    "at-risk",
    "re-engage",
    "reengage",
    "re-engagement",
    "invoice",
    "seo ",
    "pull ",
    "look up",
    "how many",
    "count of",
    "open deals",
    "crm",
    "draft ",
    "draft a",
    "draft an",
    "create a task",
    "social post",
    "brand profile",
    "brand voice",
    "search brain",
    "search the brain",
    "search web",
    "search the web",
    "brain search",
    "ad metrics",
    "ads metrics",
)


def classify_intent(message: str, *, history_len: int = 0) -> IntentKind:
    """
    Classify after recall miss. Priority: meta → image → data → fresh → complexity.
    """
    text = message.strip()
    lower = text.lower()

    if is_self_knowledge_query(text):
        return "meta"

    if any(m in lower for m in _IMAGE_MARKERS) or re.search(
        r"\b(image|banner|poster|visual|graphic)\b.*\b(for|of|showing)\b", lower
    ):
        return "needs_image"

    if any(m in lower for m in _DATA_MARKERS):
        return "needs_data"

    if any(m in lower for m in _FRESH_MARKERS):
        return "needs_fresh_info"

    if classify_question(text, history_len=history_len) == "complex":
        return "complex"

    return "simple"
