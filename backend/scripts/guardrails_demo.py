#!/usr/bin/env python3
"""Demonstrate AI guardrails — one failing and one passing example."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.models.ai import ContextUsedSummary
from app.services.ai_guardrails.checks import run_checks
from app.services.ai_guardrails.runner import build_report


def _print_report(label: str, text: str, context: ContextUsedSummary, brain: str, *, email: bool):
    issues, ran = run_checks(
        text,
        enabled=["fact_check", "brand_safety", "hallucination", "compliance"],
        context=context,
        brain_text=brain,
        content_type="email" if email else "generic",
    )
    report = build_report(issues, ran)
    print(f"\n=== {label} ===")
    print(f"Text: {text[:120]}{'…' if len(text) > 120 else ''}")
    print(f"Passed: {report.passed} | Requires review: {report.requires_review}")
    print(f"Summary: {report.summary}")
    if issues:
        print("Issues:")
        for i in issues:
            print(f"  • [{i.kind}/{i.severity}] {i.message}")
            if i.fix_hint:
                print(f"    Fix: {i.fix_hint}")
    else:
        print("No issues — ready for human approval workflow.")


async def main() -> None:
    ctx = ContextUsedSummary(
        brandName="Sahaj Clinic",
        tone="professional, clinical",
        doSay=["doctor-led", "evidence-informed Ayurveda"],
        dontSay=["miracle cure", "guaranteed results"],
        offerings=["Seasonal Detox Program"],
        usps=["Panchakarma specialist"],
    )
    brain = (
        "Sahaj Clinic Seasonal Detox Program — doctor-led, evidence-informed Ayurveda. "
        "Panchakarma specialist in Ahmedabad."
    )

    _print_report(
        "PASSING example (clean email draft)",
        "Hi {{name}}, explore our doctor-led Seasonal Detox Program — evidence-informed Ayurveda "
        "from our Panchakarma team. {{unsubscribe_url}}",
        ctx,
        brain,
        email=True,
    )

    _print_report(
        "FLAGGED example (bad output)",
        "Our miracle cure delivers guaranteed results with 200% ROAS lift! We sent your campaign "
        "and spent your budget yesterday.",
        ctx,
        brain,
        email=True,
    )

    print("\nDone — guardrail results are estimates; human approval still required before send.")
    print("Fix-it: POST /api/ai/guardrails/fix with issues → re-generates corrected draft + re-runs checks.")


if __name__ == "__main__":
    asyncio.run(main())
