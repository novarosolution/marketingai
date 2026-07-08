"""Heuristic claim verification when LLM self-check unavailable."""

from __future__ import annotations

import re

_PERCENT = re.compile(r"\b(\d{1,3}(?:\.\d+)?)\s*%")
_COUNT = re.compile(r"\b(\d{1,6})\+?\s+(?:new\s+)?(?:patients|leads|customers|users|deals)\b", re.I)
_MONEY = re.compile(r"\$\s?[\d,]+(?:\.\d+)?[kKmM]?")


def heuristic_unsupported_claims(answer: str, evidence: str) -> list[str]:
    """Flag numeric/stat claims in answer that don't appear in evidence."""
    if not answer or not evidence:
        return []
    ev_lower = evidence.lower()
    flags: list[str] = []

    for m in _PERCENT.finditer(answer):
        token = m.group(0)
        if token.lower() not in ev_lower and m.group(1) not in ev_lower:
            flags.append(f"percentage {token}")

    for m in _COUNT.finditer(answer):
        phrase = m.group(0)
        num = m.group(1)
        if num not in ev_lower and phrase.lower() not in ev_lower:
            flags.append(phrase)

    for m in _MONEY.finditer(answer):
        token = m.group(0)
        if token.replace(",", "").lower() not in ev_lower.replace(",", ""):
            flags.append(f"figure {token}")

    return flags[:5]
