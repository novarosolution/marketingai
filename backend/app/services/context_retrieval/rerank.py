"""Hybrid re-ranking — vector similarity + lexical overlap + metadata boosts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

_TOKEN_RE = re.compile(r"[a-z0-9]+", re.I)
_STOP = frozenset(
    {
        "the",
        "and",
        "for",
        "our",
        "what",
        "how",
        "why",
        "with",
        "from",
        "this",
        "that",
        "your",
        "about",
        "have",
        "does",
        "are",
        "was",
        "can",
        "you",
        "their",
        "they",
        "will",
        "should",
    }
)


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(text) if len(t) > 2 and t.lower() not in _STOP}


def lexical_overlap(query: str, text: str) -> float:
    q = _tokens(query)
    if not q:
        return 0.0
    t = _tokens(text)
    if not t:
        return 0.0
    return len(q & t) / len(q)


def phrase_boost(query: str, text: str) -> float:
    """Reward contiguous phrase matches (e.g. client name, product)."""
    ql = query.lower().strip()
    tl = text.lower()
    boost = 0.0
    # 2–4 word windows from query
    words = [w for w in ql.split() if len(w) > 2]
    for n in (4, 3, 2):
        for i in range(len(words) - n + 1):
            phrase = " ".join(words[i : i + n])
            if len(phrase) >= 6 and phrase in tl:
                boost = max(boost, 0.08 * n)
    return min(boost, 0.25)


@dataclass
class RankedItem:
    item_id: str
    kind: str
    title: str
    text: str
    vector_score: float
    relevance: float
    meta: dict[str, Any]


def hybrid_relevance(
    query: str,
    text: str,
    vector_score: float,
    *,
    pinned: bool = False,
    client_boost: bool = False,
    recency_boost: float = 0.0,
) -> float:
    lex = lexical_overlap(query, text)
    phrase = phrase_boost(query, text)
    score = vector_score * 0.58 + lex * 0.32 + phrase + recency_boost
    if pinned:
        score = max(score, 0.88)
    if client_boost:
        score = min(1.0, score + 0.06)
    return max(0.0, min(1.0, score))


def dedupe_by_text(items: list[RankedItem], *, min_jaccard: float = 0.72) -> list[RankedItem]:
    """Drop near-duplicate snippets (keep highest relevance)."""
    kept: list[RankedItem] = []
    for item in sorted(items, key=lambda x: x.relevance, reverse=True):
        t_i = _tokens(item.text[:400])
        if not t_i:
            kept.append(item)
            continue
        duplicate = False
        for prev in kept:
            t_p = _tokens(prev.text[:400])
            if not t_p:
                continue
            inter = len(t_i & t_p)
            union = len(t_i | t_p) or 1
            if inter / union >= min_jaccard:
                duplicate = True
                break
        if not duplicate:
            kept.append(item)
    return kept


def fit_char_budget(items: list[RankedItem], max_chars: int, *, per_item_cap: int) -> list[RankedItem]:
    """Include highest-relevance items until char budget exhausted."""
    total = 0
    selected: list[RankedItem] = []
    for item in sorted(items, key=lambda x: x.relevance, reverse=True):
        snippet_len = min(len(item.text), per_item_cap) + len(item.title) + 40
        if total + snippet_len > max_chars and selected:
            break
        selected.append(item)
        total += snippet_len
    return selected
