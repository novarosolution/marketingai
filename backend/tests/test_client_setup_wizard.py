"""Tests for guided client setup wizard."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from app.services.client_setup_wizard import (
    build_wizard_read,
    create_wizard_client,
    finish_wizard,
    save_wizard_step,
)
from app.models.client_setup_wizard import SetupWizardBasics
from tests.conftest import TEST_CLIENT_ID, TEST_TEAM_ID

SUB_ACCOUNT_ID = TEST_CLIENT_ID  # reuse object id as sub-account in mocks


def _basics() -> SetupWizardBasics:
    return SetupWizardBasics(
        name="Test Wellness Co",
        industry="Healthcare",
        type="service",
        contact={"email": "hello@testwellness.in", "phone": "+91 9876543210", "whatsapp": "+91 9876543210"},
        brandName="Test Wellness",
        city="Ahmedabad",
        website="https://testwellness.in",
        languages=["English", "Hindi"],
    )


@pytest.mark.asyncio
async def test_create_wizard_client_sets_onboarding_status():
    mock_db = MagicMock()
    inserted_id = TEST_CLIENT_ID
    mock_db.clients.insert_one = AsyncMock(return_value=MagicMock(inserted_id=inserted_id))
    mock_db.clients.find_one = AsyncMock(
        return_value={
            "_id": inserted_id,
            "name": "Test Wellness Co",
            "industry": "Healthcare",
            "type": "service",
            "status": "onboarding",
            "contact": {"email": "hello@testwellness.in", "phone": "", "whatsapp": ""},
            "brandProfile": {"brandName": "Test Wellness", "city": "Ahmedabad"},
            "setupWizard": {"currentStep": "basics", "completedSteps": [], "mode": "new"},
        }
    )

    doc = await create_wizard_client(
        mock_db,
        team_id=TEST_TEAM_ID,
        sub_account_id=str(SUB_ACCOUNT_ID),
        basics=_basics(),
    )
    assert doc["name"] == "Test Wellness Co"
    mock_db.clients.insert_one.assert_called_once()
    inserted = mock_db.clients.insert_one.call_args[0][0]
    assert inserted["status"] == "onboarding"
    assert inserted["setupWizard"]["currentStep"] == "about"
    assert "basics" in inserted["setupWizard"]["completedSteps"]


@pytest.mark.asyncio
async def test_save_wizard_step_advances_current_step():
    mock_db = MagicMock()
    client_doc = {
        "_id": TEST_CLIENT_ID,
        "name": "Test Wellness Co",
        "industry": "Healthcare",
        "type": "service",
        "contact": {"email": "a@b.in", "phone": "", "whatsapp": ""},
        "brandProfile": {},
        "setupWizard": {"currentStep": "about", "completedSteps": ["basics"], "mode": "new"},
    }
    mock_db.clients.find_one = AsyncMock(return_value=client_doc)
    mock_db.clients.update_one = AsyncMock()

    from app.models.brand_profile import BrandProfileUpdate

    await save_wizard_step(
        mock_db,
        str(TEST_CLIENT_ID),
        step="about",
        brand_profile=BrandProfileUpdate(oneLiner="Trusted wellness in Ahmedabad"),
    )
    mock_db.clients.update_one.assert_called_once()
    wizard = mock_db.clients.update_one.call_args[0][1]["$set"]["setupWizard"]
    assert "about" in wizard["completedSteps"]
    assert wizard["currentStep"] == "offerings"


def test_build_wizard_read_includes_summary():
    doc = {
        "_id": TEST_CLIENT_ID,
        "name": "Test Wellness Co",
        "industry": "Healthcare",
        "type": "service",
        "contact": {"email": "a@b.in", "phone": "", "whatsapp": ""},
        "brandProfile": {
            "brandName": "Test Wellness",
            "oneLiner": "Wellness you trust",
            "offerings": [{"name": "Detox", "description": "14-day"}],
            "voice": {"tone": "warm"},
            "goals": {"goals": ["Grow leads"], "priorityChannels": ["WhatsApp"]},
        },
        "brandNotes": "",
        "setupWizard": {
            "currentStep": "review",
            "completedSteps": ["basics", "about"],
            "mode": "new",
            "connectSkipped": True,
            "portalSkipped": False,
        },
    }
    read = build_wizard_read(doc)
    assert read.client_id == str(TEST_CLIENT_ID)
    assert read.summary is not None
    assert read.summary.offerings_count == 1
    assert read.summary.tone == "warm"


@pytest.mark.asyncio
async def test_wizard_create_endpoint(client: AsyncClient, auth_override, mock_db):
    sub_id = SUB_ACCOUNT_ID
    with patch(
        "app.utils.crud.get_doc_or_404",
        new_callable=AsyncMock,
        return_value={"_id": sub_id, "teamId": TEST_TEAM_ID},
    ), patch(
        "app.routers.client_setup_wizard.check_client_limit",
        new_callable=AsyncMock,
    ), patch(
        "app.services.billing.check_usage_limits",
        new_callable=AsyncMock,
    ), patch(
        "app.routers.client_setup_wizard.log_audit",
        new_callable=AsyncMock,
    ), patch(
        "app.routers.client_setup_wizard.create_wizard_client",
        new_callable=AsyncMock,
    ) as create:
        create.return_value = {
            "_id": TEST_CLIENT_ID,
            "name": "Test Wellness Co",
            "industry": "Healthcare",
            "type": "service",
            "status": "onboarding",
            "contact": {"email": "hello@testwellness.in", "phone": "", "whatsapp": ""},
            "brandProfile": {"brandName": "Test Wellness", "city": "Ahmedabad", "website": "https://testwellness.in", "languages": ["English"]},
            "brandNotes": "",
            "setupWizard": {"currentStep": "basics", "completedSteps": [], "mode": "new", "connectSkipped": False, "portalSkipped": False, "startedAt": "2026-06-15T00:00:00Z"},
        }
        res = await client.post(
            "/api/clients/setup-wizard",
            json={
                "subAccountId": str(sub_id),
                "basics": {
                    "name": "Test Wellness Co",
                    "industry": "Healthcare",
                    "type": "service",
                    "contact": {"email": "hello@testwellness.in", "phone": "+91 9876543210", "whatsapp": "+91 9876543210"},
                    "brandName": "Test Wellness",
                    "city": "Ahmedabad",
                    "website": "https://testwellness.in",
                    "languages": ["English", "Hindi"],
                },
            },
        )
    assert res.status_code == 201
    assert res.json()["clientId"] == str(TEST_CLIENT_ID)


@pytest.mark.asyncio
async def test_finish_wizard_seeds_content_and_activates():
    mock_db = MagicMock()
    mock_db.clients.find_one = AsyncMock(
        return_value={
            "_id": TEST_CLIENT_ID,
            "name": "Test Wellness Co",
            "brandProfile": {
                "brandName": "Test Wellness",
                "offerings": [{"name": "Detox Program"}],
                "voice": {"tone": "warm, trustworthy"},
            },
            "setupWizard": {"currentStep": "review", "completedSteps": ["basics"], "mode": "new"},
        }
    )
    mock_db.clients.update_one = AsyncMock()
    mock_db.content.insert_one = AsyncMock()
    mock_db.custom_dashboards.find_one = AsyncMock(return_value=None)
    mock_db.custom_dashboards.insert_one = AsyncMock()
    mock_db.brand_kits.update_one = AsyncMock()

    user = {"_id": "user1", "teamId": TEST_TEAM_ID, "role": "manager"}

    with patch(
        "app.services.ai_client_context.client_aware_json",
        new_callable=AsyncMock,
        side_effect=Exception("skip ai"),
    ), patch(
        "app.services.ai_briefing.generate_daily_briefing",
        new_callable=AsyncMock,
        return_value={"_id": "brief1"},
    ), patch(
        "app.services.flow_orchestrator.emit_flow_event",
        new_callable=AsyncMock,
    ):
        result = await finish_wizard(mock_db, str(TEST_CLIENT_ID), user)

    assert result["status"] == "active"
    assert result["contentItemsSeeded"] >= 7
    mock_db.clients.update_one.assert_called_once()
    update = mock_db.clients.update_one.call_args[0][1]["$set"]
    assert update["status"] == "active"
