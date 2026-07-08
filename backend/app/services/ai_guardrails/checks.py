"""Deterministic guardrail checks on AI output text."""

from __future__ import annotations

import re
from typing import Literal

from app.models.ai import ContextUsedSummary
from app.models.ai_guardrails import (
    ContentType,
    GuardrailCheckKind,
    GuardrailIssue,
)

# Claims that need substantiation or are disallowed in marketing copy
FALSE_CLAIM_PATTERNS: list[tuple[str, str]] = [
    (r"\bguaranteed?\s+(results?|outcomes?|success)\b", "Avoid guaranteed results claims"),
    (r"\b100\s*%\s*(success|results?|conversion)\b", "100% success claims are not allowed"),
    (r"\bmiracle\s+cure\b", "Medical miracle claims are not allowed"),
    (r"\bcure\s+(all|every)\b", "Absolute cure claims are not allowed"),
    (r"\bno\s+risk\b", "Risk-free claims need substantiation"),
]

AUTO_ACTION_PATTERNS: list[tuple[str, str]] = [
    (r"\b(we|I)\s+(sent|published|posted|spent|launched)\b", "Do not claim sends/spend — proposals only"),
    (r"\bhas been sent\b", "Do not claim message was sent"),
    (r"\bbudget\s+(was|has been)\s+spent\b", "Do not claim budget was spent"),
]

UNCERTAINTY_OVERCONFIDENCE: list[tuple[str, str]] = [
    (r"\bproven to (double|triple|increase)\b", "Specific uplift claims need cited data"),
    (r"\b(always|never)\s+(works|fails)\b", "Absolute always/never claims are risky"),
    (r"\b\d+\s*%\s+(increase|lift|growth)\b", "Percentage uplift should be supported by Brain/data"),
]

STAT_PATTERN = re.compile(
    r"(?:₹\s?[\d,]+(?:\.\d+)?|\d+(?:\.\d+)?\s*%|\d+(?:\.\d+)?x\s*(?:ROAS|roas|return))",
    re.IGNORECASE,
)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower().strip())


def _find_matches(text: str, patterns: list[tuple[str, str]]) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for pattern, hint in patterns:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            found.append((m.group(0), hint))
    return found


def check_brand_safety(
    text: str,
    *,
    dont_say: list[str],
    do_say: list[str],
    tone: str,
) -> list[GuardrailIssue]:
    issues: list[GuardrailIssue] = []
    lower = text.lower()

    for phrase in dont_say:
        p = phrase.strip()
        if not p:
            continue
        if p.lower() in lower:
            issues.append(
                GuardrailIssue(
                    kind="brand_safety",
                    severity="block",
                    message=f"Contains don't-say phrase: “{p}”",
                    fixHint=f"Remove or rephrase “{p}” per brand guidelines.",
                    excerpt=p,
                )
            )

    if tone and len(text) > 80:
        tone_l = tone.lower()
        if "professional" in tone_l or "clinical" in tone_l or "formal" in tone_l:
            casual_markers = ["lol", "omg", "🔥🔥", "!!!", "yolo", "bro"]
            for c in casual_markers:
                if c in lower:
                    issues.append(
                        GuardrailIssue(
                            kind="brand_safety",
                            severity="warn",
                            message=f"Tone mismatch: casual marker “{c}” vs {tone} voice",
                            fixHint=f"Rewrite in a {tone} voice.",
                            excerpt=c,
                        )
                    )

    if do_say and len(text) > 120:
        if not any(d.lower() in lower for d in do_say if d.strip()):
            issues.append(
                GuardrailIssue(
                    kind="brand_safety",
                    severity="warn",
                    message="Missing preferred brand phrases from do-say list",
                    fixHint=f"Weave in approved phrases such as: {', '.join(do_say[:3])}.",
                )
            )

    return issues


def check_compliance(text: str, *, content_type: ContentType) -> list[GuardrailIssue]:
    issues: list[GuardrailIssue] = []
    lower = text.lower()

    for match, hint in _find_matches(text, FALSE_CLAIM_PATTERNS):
        issues.append(
            GuardrailIssue(
                kind="compliance",
                severity="block",
                message=f"Potentially false or non-compliant claim: “{match}”",
                fixHint=hint,
                excerpt=match,
            )
        )

    if content_type == "email":
        has_unsub = (
            "{{unsubscribe_url}}" in text
            or "unsubscribe" in lower
            or "/email/unsubscribe/" in lower
        )
        if not has_unsub:
            issues.append(
                GuardrailIssue(
                    kind="compliance",
                    severity="block",
                    message="Email missing unsubscribe link or {{unsubscribe_url}} placeholder",
                    fixHint="Add footer with {{unsubscribe_url}} or clear unsubscribe text.",
                )
            )

    return issues


def check_hallucination_uncertainty(text: str) -> list[GuardrailIssue]:
    issues: list[GuardrailIssue] = []

    for match, hint in _find_matches(text, AUTO_ACTION_PATTERNS):
        issues.append(
            GuardrailIssue(
                kind="hallucination",
                severity="block",
                message=f"Claims action already taken: “{match}”",
                fixHint=hint,
                excerpt=match,
            )
        )

    for match, hint in _find_matches(text, UNCERTAINTY_OVERCONFIDENCE):
        issues.append(
            GuardrailIssue(
                kind="hallucination",
                severity="warn",
                message=f"Overconfident or unsourced claim: “{match}”",
                fixHint=hint + " Soften or cite Brain/knowledge base.",
                excerpt=match,
            )
        )

    if re.search(r"\b(according to (?:a|our) study|research shows)\b", text, re.I):
        if not re.search(r"\b(client|brain|knowledge|data|report)\b", text, re.I):
            issues.append(
                GuardrailIssue(
                    kind="hallucination",
                    severity="warn",
                    message="References research/study without citing a source",
                    fixHint="Cite Brain document or remove unsourced research reference.",
                )
            )

    return issues


def _corpus_from_context(context: ContextUsedSummary | None, brain_text: str) -> str:
    parts: list[str] = [brain_text or ""]
    if context:
        parts.extend(
            [
                context.brand_name,
                context.one_liner,
                context.tone,
                " ".join(context.do_say),
                " ".join(context.offerings),
                " ".join(context.usps),
                " ".join(context.personas),
                " ".join(context.goals),
            ]
        )
    return _norm(" ".join(p for p in parts if p))


def check_facts(
    text: str,
    *,
    context: ContextUsedSummary | None,
    brain_text: str,
) -> list[GuardrailIssue]:
    issues: list[GuardrailIssue] = []
    corpus = _corpus_from_context(context, brain_text)
    if not corpus.strip():
        return issues

    stats = STAT_PATTERN.findall(text)
    seen: set[str] = set()
    for stat in stats:
        key = _norm(stat)
        if key in seen:
            continue
        seen.add(key)
        # Normalize for matching: strip commas, compare digits
        digits = re.sub(r"[^\d.]", "", stat)
        if not digits:
            continue
        corpus_has = digits in re.sub(r"[^\d.]", "", corpus) or key in corpus
        if not corpus_has:
            issues.append(
                GuardrailIssue(
                    kind="fact_check",
                    severity="warn",
                    message=f"Stat/figure not found in Brain or client context: “{stat}”",
                    fixHint="Remove, soften, or verify against Brain/knowledge base before publishing.",
                    excerpt=stat,
                )
            )

    return issues


def run_checks(
    text: str,
    *,
    enabled: list[GuardrailCheckKind],
    context: ContextUsedSummary | None,
    brain_text: str,
    content_type: ContentType,
) -> tuple[list[GuardrailIssue], list[GuardrailCheckKind]]:
    issues: list[GuardrailIssue] = []
    ran: list[GuardrailCheckKind] = []

    dont_say = list(context.dont_say) if context else []
    do_say = list(context.do_say) if context else []
    tone = context.tone if context else ""

    if "brand_safety" in enabled:
        ran.append("brand_safety")
        issues.extend(check_brand_safety(text, dont_say=dont_say, do_say=do_say, tone=tone))

    if "compliance" in enabled:
        ran.append("compliance")
        issues.extend(check_compliance(text, content_type=content_type))

    if "hallucination" in enabled:
        ran.append("hallucination")
        issues.extend(check_hallucination_uncertainty(text))

    if "fact_check" in enabled:
        ran.append("fact_check")
        issues.extend(check_facts(text, context=context, brain_text=brain_text))

    return issues, ran


def content_type_for_feature(feature: str) -> ContentType:
    if feature.startswith("email"):
        return "email"
    if feature.startswith("social"):
        return "social"
    if feature in ("messaging_broadcast", "thread_summary"):
        return "sms"
    if feature in ("ads_optimize", "studio"):
        return "ads"
    return "generic"
