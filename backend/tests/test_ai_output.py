"""AI output quality — length guidance, polish, formatting."""

from __future__ import annotations

from app.services.ai_output import (
    length_tier,
    output_guidance_for_message,
    polish_ai_output,
    sample_formatted_answers,
)


def test_brief_questions_get_brief_guidance():
    assert length_tier("What's our CTR?") == "brief"
    g = output_guidance_for_message("What's our CTR?")
    assert "BRIEF" in g
    assert "2–5 sentences" in g or "2-5 sentences" in g


def test_complex_questions_get_detailed_guidance():
    q = (
        "Compare Meta vs Google for Sahaj Clinic, analyze lead drop, "
        "and give a step-by-step plan for next week."
    )
    assert length_tier(q) == "detailed"
    g = output_guidance_for_message(q)
    assert "DETAILED" in g


def test_how_to_gets_structured_guidance():
    g = output_guidance_for_message("How do I launch a WhatsApp broadcast campaign?")
    assert length_tier("How do I launch a WhatsApp broadcast campaign?") == "structured"
    assert "STRUCTURED" in g or "numbered" in g.lower()


def test_polish_strips_filler_openers():
    raw = "Great question! I'd be happy to help.\n\n**Answer:** 4 Reels per week."
    out = polish_ai_output(raw)
    assert "Great question" not in out
    assert "4 Reels per week" in out


def test_polish_collapses_duplicate_paragraphs():
    raw = "Same line.\n\nSame line.\n\nNew info."
    out = polish_ai_output("Same line.\n\nSame line.\n\nNew info.")
    assert out.count("Same line.") == 1
    assert "New info." in out


def test_sample_answers_include_varied_markdown():
    samples = sample_formatted_answers()
    assert len(samples) >= 4
    labels = {s["label"] for s in samples}
    assert "Brief factual" in labels
    assert "Comparison table" in labels
    table = next(s for s in samples if "table" in s["label"].lower())
    assert "|" in table["answer"]
    snippet = next(s for s in samples if "snippet" in s["label"].lower())
    assert "```" in snippet["answer"]
