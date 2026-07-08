"""Question complexity routing — simple (fast) vs complex (deep reasoning)."""

from __future__ import annotations

import re

Complexity = str  # "simple" | "complex"

_COMPLEX_MARKERS = (
    "compare",
    "analyze",
    "analysis",
    "step by step",
    "step-by-step",
    "for each",
    "multiple",
    "prioriti",
    "and also",
    "as well as",
    "first ",
    "second ",
    "third ",
    "1.",
    "2.",
    "why and how",
    "pros and cons",
    "trade-off",
    "tradeoff",
    "strategy for",
    "plan for",
    "across all clients",
    "all clients",
    "week plan",
    "action plan",
)

_SIMPLE_PATTERNS = (
    re.compile(r"^what(?:'s| is) (?:our|the|my) \w+", re.I),
    re.compile(r"^how (?:is|are|do|does|many|much)", re.I),
    re.compile(r"^define ", re.I),
    re.compile(r"^explain (?:what|how) \w+ is", re.I),
)


def classify_question(message: str, history_len: int = 0) -> Complexity:
    """
    Route simple factual questions to fast path; multi-part/strategic to deep path.
    Self-knowledge and agent-tool queries should be handled before calling this.
    """
    text = message.strip()
    lower = text.lower()
    word_count = len(text.split())

    if word_count <= 12 and text.count("?") <= 1:
        for pat in _SIMPLE_PATTERNS:
            if pat.match(text):
                return "simple"

    if word_count > 80 or text.count("?") >= 2:
        return "complex"

    if any(m in lower for m in _COMPLEX_MARKERS):
        return "complex"

    # Multiple sentences with conjunctions
    if lower.count(" and ") >= 2 or (" and " in lower and "?" in lower and word_count > 25):
        return "complex"

    if word_count > 45:
        return "complex"

    return "simple"
