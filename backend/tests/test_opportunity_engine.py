"""Opportunity engine — scan, cascade routing, draft actions."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from app.services.opportunity_engine import gather_opportunity_signals, scan_client_opportunities
from tests.conftest import TEST_CLIENT_ID, TEST_TEAM_ID, TEST_USER

SAHAJ_CLIENT = {
    "_id": TEST_CLIENT_ID,
    "teamId": TEST_TEAM_ID,
    "name": "Sahaj Clinic",
    "status": "active",
    "brandProfile": {
        "brandName": "Sahaj Clinic",
        "offerings": [{"name": "Detox Program"}],
        "goals": {"priorityChannels": ["Instagram Reels", "WhatsApp"]},
        "voice": {"doSay": ["doctor-led"], "dontSay": ["miracle cure"]},
    },
}


def _mock_db_opportunity() -> MagicMock:
    mock_db = MagicMock()
    mock_db.integrations.find = MagicMock(
        return_value=MagicMock(to_list=AsyncMock(return_value=[]))
    )
    mock_db.contacts.find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(
                return_value=MagicMock(limit=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[]))))
            )
        )
    )
    mock_db.ad_sets.find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(return_value=MagicMock(limit=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[])))))
        )
    )
    mock_db.reviews.find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(return_value=MagicMock(limit=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[])))))
        )
    )
    mock_db.deals.find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(return_value=MagicMock(limit=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[])))))
        )
    )
    mock_db.email_campaigns.count_documents = AsyncMock(return_value=2)
    mock_db.social_posts.count_documents = AsyncMock(return_value=0)
    mock_db.client_opportunities.find_one = AsyncMock(return_value=None)
    mock_db.client_opportunities.delete_many = AsyncMock()
    mock_db.client_opportunities.insert_one = AsyncMock(return_value=MagicMock(inserted_id=TEST_CLIENT_ID))
    return mock_db


@pytest.mark.asyncio
async def test_gather_signals_includes_priority_channels():
    mock_db = _mock_db_opportunity()
    with patch(
        "app.services.opportunity_engine.get_client_doc",
        new_callable=AsyncMock,
        return_value=SAHAJ_CLIENT,
    ):
        signals = await gather_opportunity_signals(mock_db, str(TEST_CLIENT_ID))
    assert "Instagram Reels" in signals.get("priorityChannels", [])


@pytest.mark.asyncio
async def test_scan_uses_opportunity_scan_cascade():
    mock_db = _mock_db_opportunity()
    ai_result = {
        "opportunities": [
            {
                "kind": "cold_leads",
                "title": "Re-engage cold detox leads",
                "reasoning": "MQL contacts inactive; Detox Program fits doctor-led positioning.",
                "recommendation": "WhatsApp re-engagement campaign.",
                "priority": 1,
                "signals": ["5 cold MQL contacts"],
                "draftAction": {
                    "kind": "save_whatsapp_broadcast_draft",
                    "label": "Draft: detox re-engagement",
                    "payload": {"message": "doctor-led Detox Program"},
                },
            }
        ]
    }
    trace = {"mode": "draft+finalize", "draftProvider": "groq", "finalProvider": "claude"}

    with patch(
        "app.services.opportunity_engine.gather_opportunity_signals",
        new_callable=AsyncMock,
        return_value={"coldLeads": [{"name": "Priya"}]},
    ), patch(
        "app.services.opportunity_engine.summarize_client_metrics",
        new_callable=AsyncMock,
        return_value="Metrics: 10 leads",
    ), patch(
        "app.services.opportunity_engine.prepare_client_ai",
        new_callable=AsyncMock,
    ) as prep, patch(
        "app.services.opportunity_engine.cascade_generate_json",
        new_callable=AsyncMock,
        return_value=(ai_result, trace),
    ) as cascade:
        from app.services.ai_client_context import ClientAIPackage, extract_context_used

        ctx = extract_context_used(SAHAJ_CLIENT)
        prep.return_value = ClientAIPackage(str(TEST_CLIENT_ID), "KB", ctx)

        result = await scan_client_opportunities(
            mock_db,
            client_id=str(TEST_CLIENT_ID),
            user=TEST_USER,
            force=True,
        )

    assert cascade.call_args.kwargs["feature"] == "opportunity_scan"
    assert len(result["opportunities"]) == 1
    assert "doctor-led" in result["opportunities"][0]["reasoning"] or "Detox" in result["opportunities"][0]["title"]


@pytest.mark.asyncio
async def test_draft_action_creates_proposal(client: AsyncClient, auth_override, mock_db):
    opp_id = str(TEST_CLIENT_ID)
    opp_doc = {
        "_id": TEST_CLIENT_ID,
        "clientId": TEST_CLIENT_ID,
        "status": "open",
        "title": "Re-engage leads",
        "reasoning": "Cold leads",
        "draftAction": {
            "kind": "save_email_draft",
            "label": "Draft: re-engagement email",
            "payload": {"subject": "We miss you", "bodyHtml": "<p>Detox Program</p>"},
        },
    }
    mock_db.ai_proposals.insert_one = AsyncMock(return_value=MagicMock(inserted_id=TEST_CLIENT_ID))
    mock_db.client_opportunities.update_one = AsyncMock()
    mock_db.audit_logs.insert_one = AsyncMock()

    with patch(
        "app.routers.growth_opportunities.assert_client_in_team",
        new_callable=AsyncMock,
    ), patch(
        "app.routers.growth_opportunities.get_doc_or_404",
        new_callable=AsyncMock,
        return_value=opp_doc,
    ):
        res = await client.post(f"/api/growth/opportunities/{opp_id}/draft-action")

    assert res.status_code == 200
    assert res.json()["proposalId"]
