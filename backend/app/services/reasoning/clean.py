"""Strip internal scratch work from user-facing answers."""

from __future__ import annotations

import re

_SCRATCH_LINE = re.compile(
    r"^(?:step\s*\d+|first[,:\s]|second[,:\s]|third[,:\s]|internal plan|scratch|working:|"
    r"let me think|i will (?:first|now)|planning:|approach:)",
    re.I,
)
_NUMBERED_STEP = re.compile(r"^\d+[\).\]]\s*(?:first|step|gather|analyze)", re.I)
_INTERNAL_BLOCK = re.compile(
    r"(?:INTERNAL PLAN|SCRATCH WORK|REASONING TRACE)\s*:.*?(?:\n\n|\Z)",
    re.I | re.S,
)


def clean_final_answer(text: str) -> str:
    """Remove planning/scratch artifacts; keep concise user-facing prose."""
    if not text:
        return text
    text = _INTERNAL_BLOCK.sub("", text).strip()
    lines = text.split("\n")
    kept: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            kept.append(line)
            continue
        if _SCRATCH_LINE.match(stripped):
            continue
        if _NUMBERED_STEP.match(stripped):
            continue
        kept.append(line)
    out = "\n".join(kept).strip()
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out or text.strip()
