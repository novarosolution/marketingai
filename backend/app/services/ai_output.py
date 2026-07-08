"""Output quality — markdown structure, length, ambiguity, post-polish."""

from __future__ import annotations

import re

OUTPUT_QUALITY_RULES = """
OUTPUT QUALITY (mandatory for every reply):
- Use clean markdown: ## / ### headings, bullet or numbered lists, markdown tables when comparing 2+ items, fenced ``` code blocks for copy/templates/snippets the user might reuse.
- No filler ("Certainly!", "Great question!", "I'd be happy to", "As an AI"). No repeated sentences or duplicate headings.
- Match length to the question — do not over-explain simple asks.
- Ambiguity: if critical info is missing, ask ONE clarifying question OR (preferred) state a reasonable assumption in one short line and proceed — never both."""

FILLER_OPENERS = (
    re.compile(r"^(?:Certainly!?|Absolutely!?|Great question!?|Of course!?|I'd be happy to help[^\n]*\n+)", re.I | re.M),
    re.compile(r"^(?:As an AI(?: language model)?,?[^\n]*\n+)", re.I | re.M),
    re.compile(r"^(?:Thank you for (?:your )?question[^\n]*\n+)", re.I | re.M),
)

_DUP_HEADING = re.compile(r"(^#{1,3}\s.+$\n+)(?:\1)+", re.M)

_COMPLEX_MARKERS = (
    "compare",
    "analyze",
    "step by step",
    "step-by-step",
    "action plan",
    "plan for",
    "why and how",
    "across all",
)


def length_tier(message: str) -> str:
    """Map question to expected answer length."""
    text = message.strip()
    words = len(text.split())
    lower = text.lower()

    if any(w in lower for w in ("how do", "how to", "steps", "checklist", "list ")):
        return "structured"

    if words <= 8 and text.count("?") <= 1 and not any(m in lower for m in _COMPLEX_MARKERS):
        return "brief"

    if words > 40 or any(m in lower for m in _COMPLEX_MARKERS):
        return "detailed"

    return "standard"


def output_guidance_for_message(message: str) -> str:
    tier = length_tier(message)
    if tier == "brief":
        return (
            "Length: BRIEF — answer in 2–5 sentences or a tight bullet list. "
            "No intro paragraph unless essential."
        )
    if tier == "structured":
        return (
            "Length: STRUCTURED — use numbered steps or a short checklist. "
            "Keep each step to one line where possible."
        )
    if tier == "detailed":
        return (
            "Length: DETAILED — use ## sections and bullets/tables as needed, "
            "but stay concise; no essay-style padding."
        )
    return (
        "Length: STANDARD — one short intro line max, then headings/bullets. "
        "Aim for half a screen, not a wall of text."
    )


def polish_ai_output(text: str) -> str:
    """Light post-pass: strip filler openers, collapse whitespace, dedupe headings."""
    if not text or not text.strip():
        return text

    out = text.strip()
    for pat in FILLER_OPENERS:
        out = pat.sub("", out)
    out = _DUP_HEADING.sub(r"\1", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    # Collapse duplicate consecutive paragraphs
    lines = out.split("\n\n")
    deduped: list[str] = []
    for block in lines:
        b = block.strip()
        if not b:
            continue
        if deduped and deduped[-1].strip() == b:
            continue
        deduped.append(block)
    return "\n\n".join(deduped).strip()


def sample_formatted_answers() -> list[dict[str, str]]:
    """Static examples for demos/tests — varied formats."""
    return [
        {
            "label": "Brief factual",
            "question": "What's a good posting frequency for Instagram?",
            "answer": (
                "For a local clinic, **4–5 Reels + 2 static posts per week** is a solid baseline.\n\n"
                "Prioritize Reels Tue/Thu/Sat; use static posts for offers and trust builders."
            ),
        },
        {
            "label": "Structured how-to",
            "question": "How do I launch a WhatsApp broadcast?",
            "answer": (
                "## WhatsApp broadcast launch\n\n"
                "1. Export opted-in contacts from CRM (DPDP consent on file).\n"
                "2. Draft one template message — hook, offer, single CTA.\n"
                "3. Send a 50-contact test batch; check delivery and replies.\n"
                "4. Roll out to full list within 24h of the test.\n\n"
                "*Assumption: you already have template approval in Meta Business.*"
            ),
        },
        {
            "label": "Comparison table",
            "question": "Compare Meta vs Google for lead gen",
            "answer": (
                "## Meta vs Google (lead gen)\n\n"
                "| Channel | Best for | Typical CPL |\n"
                "| --- | --- | --- |\n"
                "| Meta | Awareness + form fills | ₹150–350 |\n"
                "| Google | High-intent search | ₹200–500 |\n\n"
                "**Recommendation:** Run Meta for volume; Google for treatment-specific keywords."
            ),
        },
        {
            "label": "Copy snippet",
            "question": "Draft a re-engagement SMS",
            "answer": (
                "Here's a ready-to-send SMS:\n\n"
                "```\n"
                "Hi {{name}}, we noticed you looked at our diabetes screening package. "
                "Book this week and get a free consultation. Reply YES or call us.\n"
                "```\n\n"
                "Keep under 160 chars if sending as single SMS segment."
            ),
        },
    ]
