#!/usr/bin/env python3
"""Demo — polished markdown answers (varied formats)."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ai_output import polish_ai_output, sample_formatted_answers, output_guidance_for_message


def main() -> None:
    print("=== Novaro AI Output Quality Demo ===\n")

    for sample in sample_formatted_answers():
        q = sample["question"]
        polished = polish_ai_output(sample["answer"])
        guidance = output_guidance_for_message(q)
        print(f"## {sample['label']}")
        print(f"Q: {q}")
        print(f"Guidance: {guidance.split(chr(10))[0]}")
        print("-" * 60)
        print(polished)
        print()

    print("UI: answers render as markdown with tables, lists, and copyable code blocks.")
    print("Actions on every answer: Copy | Regenerate | Shorter | Longer | Change tone | Hindi | Gujarati")


if __name__ == "__main__":
    main()
