"""AI output quality guardrails tests."""

from __future__ import annotations

import pytest
from bson import ObjectId

from app.models.ai import ContextUsedSummary
from app.services.ai_guardrails.checks import (
    check_brand_safety,
    check_compliance,
    check_facts,
    check_hallucination_uncertainty,
    run_checks,
)
from app.services.ai_guardrails.runner import build_report, resolve_feature_guardrails


@pytest.fixture
def sahaaj_context() -> ContextUsedSummary:
    return ContextUsedSummary(
        clientId="c1",
        brandName="Sahaj Clinic",
        tone="professional, clinical",
        doSay=["doctor-led", "evidence-informed Ayurveda"],
        dontSay=["miracle cure", "guaranteed results"],
        offerings=["Seasonal Detox Program"],
        usps=["Panchakarma specialist"],
    )


def test_clean_email_passes_guardrails(sahaaj_context):
    text = (
        "Hi {{name}}, our doctor-led Seasonal Detox Program uses evidence-informed Ayurveda. "
        "Unsubscribe: {{unsubscribe_url}}"
    )
    issues, ran = run_checks(
        text,
        enabled=["fact_check", "brand_safety", "hallucination", "compliance"],
        context=sahaaj_context,
        brain_text="Seasonal Detox Program doctor-led evidence-informed Ayurveda",
        content_type="email",
    )
    report = build_report(issues, ran)
    assert report.passed is True
    assert len(issues) == 0


def test_bad_output_flagged_dont_say_and_compliance(sahaaj_context):
    text = (
        "Try our miracle cure with guaranteed results and 200% growth! "
        "We sent your campaign yesterday."
    )
    issues, ran = run_checks(
        text,
        enabled=["fact_check", "brand_safety", "hallucination", "compliance"],
        context=sahaaj_context,
        brain_text="doctor-led detox",
        content_type="email",
    )
    report = build_report(issues, ran)
    assert report.passed is False
    assert report.requires_review is True
    kinds = {i.kind for i in issues}
    assert "brand_safety" in kinds
    assert "compliance" in kinds
    assert "hallucination" in kinds
    assert any(i.severity == "block" for i in issues)


def test_unsupported_stat_flagged(sahaaj_context):
    text = "Clients see 47% lift in ROAS with our program."
    issues = check_facts(
        text,
        context=sahaaj_context,
        brain_text="doctor-led detox program panchakarma",
    )
    assert any(i.kind == "fact_check" for i in issues)
    assert any("47" in i.excerpt for i in issues)


def test_email_missing_unsubscribe_blocked():
    text = "Hello {{name}}, book your consultation today."
    issues = check_compliance(text, content_type="email")
    assert any("unsubscribe" in i.message.lower() for i in issues)


def test_brand_safety_catches_dont_say():
    issues = check_brand_safety(
        "This miracle cure works wonders.",
        dont_say=["miracle cure"],
        do_say=[],
        tone="",
    )
    assert len(issues) == 1
    assert issues[0].severity == "block"


def test_hallucination_auto_send_flagged():
    issues = check_hallucination_uncertainty("We published your post and spent the budget.")
    assert any("published" in i.message.lower() or "spent" in i.message.lower() for i in issues)


def test_resolve_feature_guardrails_disabled():
    settings = {"guardrailsEnabled": False}
    enabled, checks = resolve_feature_guardrails(settings, "email")
    assert enabled is False
    assert checks == []


def test_resolve_feature_guardrails_per_check():
    settings = {
        "guardrailsEnabled": True,
        "guardrailFeatures": {
            "email": {
                "enabled": True,
                "checks": {
                    "factCheck": False,
                    "brandSafety": True,
                    "hallucination": True,
                    "compliance": True,
                },
            }
        },
    }
    enabled, checks = resolve_feature_guardrails(settings, "email")
    assert enabled is True
    assert "brand_safety" in checks
    assert "fact_check" not in checks


@pytest.mark.asyncio
async def test_fix_guardrail_regenerates_and_rechecks():
    from unittest.mock import AsyncMock, patch

    from app.models.ai_guardrails import GuardrailFixRequest, GuardrailIssue, GuardrailReport
    from app.services.ai_guardrails.fix import fix_guardrail_output
    from tests.fake_mongo import FakeDB

    db = FakeDB()
    team_id = ObjectId()
    user_id = ObjectId()
    bad = "Our miracle cure delivers guaranteed results! We sent your campaign."
    fixed = (
        "Hi {{name}}, explore our doctor-led Seasonal Detox Program. {{unsubscribe_url}}"
    )
    passed = GuardrailReport(passed=True, checksRun=["compliance", "brand_safety"], summary="ok")
    issues = [
        GuardrailIssue(
            kind="brand_safety",
            severity="block",
            message="Contains don't-say phrase: miracle cure",
            fixHint="Remove miracle cure",
        )
    ]
    payload = GuardrailFixRequest(
        text=bad,
        feature="email",
        contentType="email",
        issues=issues,
    )

    mock_pkg = type(
        "Pkg",
        (),
        {"client_id": None, "context_used": None},
    )()

    with patch(
        "app.services.ai_guardrails.fix.prepare_client_ai",
        new_callable=AsyncMock,
        return_value=mock_pkg,
    ), patch(
        "app.services.ai_cascade.cascade_generate_text",
        new_callable=AsyncMock,
        return_value=(fixed, {}),
    ), patch(
        "app.services.ai_guardrails.fix.run_guardrails_on_output",
        new_callable=AsyncMock,
        return_value=passed,
    ):
        result = await fix_guardrail_output(
            db, team_id=team_id, user_id=user_id, payload=payload
        )

    assert result.text == fixed
    assert result.guardrails.passed is True
    assert "review" in result.approval_note.lower()
