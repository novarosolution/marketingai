"""Client-aware AI — system prompts, context metadata, and branded output."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from app.services.ai_client_context import (
    CLIENT_AWARE_RULES,
    ROLE_EMAIL,
    ROLE_STRATEGIST,
    ClientAIPackage,
    build_client_system,
    extract_context_used,
    prepare_client_ai,
)
from tests.conftest import TEST_CLIENT_ID

SAHAJ_CLIENT = {
    "_id": TEST_CLIENT_ID,
    "name": "Sahaj Clinic",
    "industry": "Healthcare",
    "type": "service",
    "status": "active",
    "brandNotes": "Ayurvedic wellness clinic in Pune.",
    "brandProfile": {
        "brandName": "Sahaj Clinic",
        "oneLiner": "Trusted Ayurvedic wellness for modern Pune families.",
        "offerings": [{"name": "Seasonal Detox Program", "description": "14-day cleanse"}],
        "personas": [{"name": "Urban professional 30-45", "location": "Pune"}],
        "usps": ["Licensed doctors", "Transparent pricing"],
        "voice": {
            "tone": "warm, trustworthy, premium-clinical",
            "doSay": ["doctor-led", "evidence-informed Ayurveda"],
            "dontSay": ["miracle cure", "guaranteed results"],
        },
        "goals": {
            "goals": ["Grow detox program leads"],
            "priorityChannels": ["Instagram Reels", "Google Business Profile"],
        },
    },
}

SAHAJ_KB = (
    "Brand profile\n"
    "Sahaj Clinic — Trusted Ayurvedic wellness for modern Pune families.\n"
    "Offerings: Seasonal Detox Program\n"
    "Voice: warm, trustworthy, premium-clinical\n"
    "Do say: doctor-led, evidence-informed Ayurveda\n"
)


def _mock_db_for_sahaj() -> MagicMock:
    mock_db = MagicMock()
    mock_db.clients.find_one = AsyncMock(return_value=SAHAJ_CLIENT)
    mock_db.brand_kits.find_one = AsyncMock(return_value={"voice": "Warm clinical"})
    mock_db.assets.find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(
                return_value=MagicMock(
                    limit=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[])))
                )
            )
        )
    )
    mock_db.metrics.find = MagicMock(
        return_value=MagicMock(sort=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[]))))
    )
    mock_db.activities.find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(
                return_value=MagicMock(limit=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[]))))
            )
        )
    )
    return mock_db


def test_build_client_system_includes_brand_voice_and_services():
    ctx = extract_context_used(SAHAJ_CLIENT)
    pkg = ClientAIPackage(
        client_id=str(TEST_CLIENT_ID),
        knowledge_base=SAHAJ_KB,
        context_used=ctx,
    )
    system = build_client_system(ROLE_STRATEGIST, pkg)

    assert "Seasonal Detox Program" in system
    assert "doctor-led" in system
    assert "don't-say" in system.lower() or "do-say" in system.lower()
    assert CLIENT_AWARE_RULES.strip() in system
    assert "CLIENT KNOWLEDGE BASE" in system


def test_extract_context_used_surfaces_brand_facts():
    ctx = extract_context_used(SAHAJ_CLIENT)
    assert ctx.brand_name == "Sahaj Clinic"
    assert ctx.tone == "warm, trustworthy, premium-clinical"
    assert "Seasonal Detox Program" in ctx.offerings
    assert "doctor-led" in ctx.do_say
    assert "miracle cure" in ctx.dont_say


@pytest.mark.asyncio
async def test_prepare_client_ai_loads_knowledge_base():
    mock_db = _mock_db_for_sahaj()
    with patch(
        "app.services.ai_client_context.get_client_context",
        new_callable=AsyncMock,
        return_value=SAHAJ_KB,
    ):
        pkg = await prepare_client_ai(mock_db, str(TEST_CLIENT_ID))
    assert pkg.client_id == str(TEST_CLIENT_ID)
    assert "Seasonal Detox Program" in pkg.knowledge_base
    assert pkg.context_used.brand_name == "Sahaj Clinic"


@pytest.mark.asyncio
async def test_client_aware_json_passes_brand_to_system_prompt():
    mock_db = _mock_db_for_sahaj()
    branded_output = {
        "subject": "Your doctor-led Seasonal Detox Program in Pune",
        "blocks": [{"id": "b1", "type": "text", "props": {"content": "evidence-informed Ayurveda"}}],
    }

    with patch(
        "app.services.ai_client_context.prepare_client_ai",
        new_callable=AsyncMock,
    ) as prep, patch(
        "app.services.ai_generator.generate_json",
        new_callable=AsyncMock,
        return_value=branded_output,
    ) as gen:
        ctx = extract_context_used(SAHAJ_CLIENT)
        prep.return_value = ClientAIPackage(
            client_id=str(TEST_CLIENT_ID),
            knowledge_base=SAHAJ_KB,
            context_used=ctx,
        )
        from app.services.ai_client_context import client_aware_json

        data, ctx_used, _guardrails = await client_aware_json(
            mock_db, str(TEST_CLIENT_ID), ROLE_EMAIL, "Write email"
        )

    system_arg = gen.call_args.kwargs["system"]
    assert "Seasonal Detox Program" in system_arg
    assert "doctor-led" in system_arg
    assert data["subject"] == branded_output["subject"]
    assert "Seasonal Detox Program" in data["subject"]
    assert "evidence-informed Ayurveda" in data["blocks"][0]["props"]["content"]
    assert ctx_used is not None
    assert ctx_used.brand_name == "Sahaj Clinic"


@pytest.mark.asyncio
async def test_email_write_response_includes_branded_output_and_context(
    client: AsyncClient, auth_override, mock_db
):
    branded = {
        "subject": "Book your Seasonal Detox Program — doctor-led care",
        "blocks": [
            {
                "id": "b1",
                "type": "text",
                "props": {"content": "Our evidence-informed Ayurveda team in Pune welcomes you."},
            }
        ],
    }
    ctx = extract_context_used(SAHAJ_CLIENT)

    from app.models.ai_guardrails import GuardrailReport

    passed_report = GuardrailReport(passed=True, checksRun=[], summary="ok")

    with patch(
        "app.routers.ai.client_aware_json",
        new_callable=AsyncMock,
        return_value=(branded, ctx, passed_report),
    ), patch(
        "app.services.ai_guardrails.runner.run_guardrails_on_output",
        new_callable=AsyncMock,
        return_value=passed_report,
    ):
        res = await client.post(
            "/api/ai/email/write",
            json={"clientId": str(TEST_CLIENT_ID), "goal": "Promote detox", "tone": "warm"},
        )

    assert res.status_code == 200
    body = res.json()
    assert "Seasonal Detox Program" in body["subject"]
    assert "doctor-led" in body["subject"]
    assert "evidence-informed Ayurveda" in body["blocks"][0]["props"]["content"]
    assert body["contextUsed"]["brandName"] == "Sahaj Clinic"
    assert "Seasonal Detox Program" in body["contextUsed"]["offerings"]
