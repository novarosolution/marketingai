"""End-to-end cross-module flow tests (Flows A–E)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId

from app.models.common import utc_now
from app.services.appointment_booking import book_appointment
from app.services.client_clone import create_client_from_template
from app.services.content_flow import promote_content_to_social
from app.services.flow_orchestrator import emit_flow_event
from app.services.form_submit import process_form_submit
from app.services.lead_scoring import apply_score_event, ensure_default_config
from app.services.payment_provider import _mark_invoice_paid
from tests.fake_mongo import FakeCollection, FakeDB

CLIENT_ID = ObjectId()
TEAM_ID = ObjectId()
USER_ID = ObjectId()
PIPELINE_ID = ObjectId()
FORM_ID = ObjectId()
CONTACT_ID = ObjectId()
TEMPLATE_ID = ObjectId()
SUB_ACCOUNT_ID = ObjectId()


def _sample_form() -> dict:
    return {
        "_id": FORM_ID,
        "clientId": CLIENT_ID,
        "name": "Flow Demo Form",
        "fields": [
            {"id": "1", "type": "text", "label": "Name", "name": "name", "required": True},
            {"id": "2", "type": "email", "label": "Email", "name": "email", "required": True},
            {"id": "3", "type": "phone", "label": "Phone", "name": "phone", "required": False},
        ],
        "settings": {
            "tags": ["website-lead"],
            "automationRules": [{"action": "add_tag", "value": "form-lead"}],
            "submitMessage": "Thanks!",
            "dpdpConsentRequired": True,
            "honeypotField": "_hp",
        },
    }


async def _setup_flow_a_db(db: FakeDB) -> None:
    await db.lead_scoring_config.insert_one(
        {
            "clientId": CLIENT_ID,
            "rules": [
                {"eventType": "form_submit", "points": 15, "enabled": True},
                {"eventType": "meeting", "points": 12, "enabled": True},
            ],
            "thresholds": [
                {"minScore": 15, "lifecycleStage": "mql", "createDeal": False},
                {"minScore": 30, "lifecycleStage": "sql", "createDeal": True, "dealValue": 50000},
            ],
        }
    )
    await db.pipelines.insert_one(
        {
            "_id": PIPELINE_ID,
            "clientId": CLIENT_ID,
            "name": "Sales",
            "stages": ["Discovery", "Proposal", "Negotiation", "Won"],
        }
    )
    await db.workflows.insert_one(
        {
            "clientId": CLIENT_ID,
            "name": "Lead Nurture",
            "active": True,
            "trigger": {"type": "form_submit", "config": {"formId": str(FORM_ID)}},
            "steps": [
                {
                    "id": "s1",
                    "type": "action",
                    "label": "Tag",
                    "config": {"action": "add_tag", "tag": "nurture"},
                }
            ],
        }
    )
    await db.clients.insert_one(
        {"_id": CLIENT_ID, "name": "Flow Demo Client", "teamId": TEAM_ID, "status": "active"}
    )


@pytest.mark.asyncio
async def test_flow_a_lead_to_customer():
    """Form → score → deal → appointment → invoice paid → customer + review."""
    db = FakeDB()
    await _setup_flow_a_db(db)

    with patch("app.services.workflow_engine.send_outbound", new_callable=AsyncMock):
        contact_id, _ = await process_form_submit(
            db,
            form=_sample_form(),
            data={"name": "Flow Lead", "email": "flow@demo.in", "phone": "9876543210"},
            consent_given=True,
            source="landing_page",
            utm={"source": "google", "medium": "cpc", "campaign": "festive-2026"},
        )

    contact = await db.contacts.find_one({"_id": ObjectId(contact_id)})
    assert contact["score"] == 15
    assert contact["lifecycleStage"] == "mql"
    assert "utm:google" in contact["tags"]

    activities = await db.activities.find({"contactId": ObjectId(contact_id)}).to_list(50)
    assert len(activities) >= 2

    await apply_score_event(db, contact_id=contact_id, event_type="form_submit", client_id=str(CLIENT_ID))
    contact = await db.contacts.find_one({"_id": ObjectId(contact_id)})
    assert contact["score"] >= 30
    assert contact["lifecycleStage"] == "sql"

    deals = await db.deals.find({"contactId": ObjectId(contact_id)}).to_list(10)
    assert len(deals) == 1

    availability = {
        "clientId": CLIENT_ID,
        "bookingSlug": "flow-demo",
        "enabled": True,
        "services": [{"name": "Strategy Call", "durationMinutes": 30}],
        "timezone": "Asia/Kolkata",
    }
    db.availability = FakeCollection()
    await db.availability.insert_one(availability)

    start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(days=2)
    with (
        patch("app.services.appointment_booking.get_available_slots", new_callable=AsyncMock, return_value=[start]),
        patch("app.services.appointment_booking.create_calendar_event", new_callable=AsyncMock, return_value="evt-1"),
    ):
        await book_appointment(
            db,
            slug="flow-demo",
            name="Flow Lead",
            email="flow@demo.in",
            phone="9876543210",
            service="Strategy Call",
            start=start,
            consent=True,
        )

    inv_id = (
        await db.invoices.insert_one(
            {
                "clientId": CLIENT_ID,
                "contactId": ObjectId(contact_id),
                "invoiceNumber": "INV-FLOW-001",
                "amount": 25000,
                "status": "sent",
            }
        )
    ).inserted_id

    with patch("app.services.review_requests.send_review_request", new_callable=AsyncMock, return_value={"email": True}):
        await _mark_invoice_paid(db, str(inv_id))

    contact = await db.contacts.find_one({"_id": ObjectId(contact_id)})
    assert contact["lifecycleStage"] == "customer"

    post_pay_activities = await db.activities.find({"contactId": ObjectId(contact_id)}).to_list(50)
    bodies = " ".join(a["body"] for a in post_pay_activities)
    assert "customer" in bodies.lower()
    assert "review" in bodies.lower()


@pytest.mark.asyncio
async def test_flow_b_strategy_to_campaigns():
    db = FakeDB()
    await db.clients.insert_one({"_id": CLIENT_ID, "name": "Flow B Client"})

    result = await emit_flow_event(
        db,
        event_type="strategy.created",
        client_id=str(CLIENT_ID),
        payload={
            "strategyId": str(ObjectId()),
            "channels": ["meta", "google"],
            "goal": "Festive growth push",
        },
    )

    assert result["handled"] is True
    campaigns = await db.campaigns.find({"clientId": CLIENT_ID}).to_list(10)
    assert len(campaigns) == 2
    assert campaigns[0]["status"] == "draft"

    logs = await db.flow_logs.find({"flow": "B"}).to_list(5)
    assert len(logs) == 1


@pytest.mark.asyncio
async def test_flow_c_content_to_social():
    db = FakeDB()
    content_id = (
        await db.content.insert_one(
            {
                "clientId": CLIENT_ID,
                "weekOf": "2026-06-09",
                "day": "MON",
                "platform": "ig",
                "idea": "Transformation reel",
                "caption": "See results in 30 days!",
                "status": "idea",
            }
        )
    ).inserted_id

    await db.social_accounts.insert_one(
        {"clientId": CLIENT_ID, "platform": "ig", "name": "Demo IG", "status": "connected"}
    )

    post_id = await promote_content_to_social(db, content_id=str(content_id))
    assert post_id

    post = await db.social_posts.find_one({"_id": ObjectId(post_id)})
    assert post["status"] == "scheduled"
    assert post["approval"]["status"] == "approved"

    result = await emit_flow_event(
        db,
        event_type="content.scheduled",
        client_id=str(CLIENT_ID),
        payload={"contentId": str(content_id)},
    )
    assert result["handled"] is True


@pytest.mark.asyncio
async def test_flow_c_engagement_repurpose():
    db = FakeDB()
    post_id = (
        await db.social_posts.insert_one(
            {
                "clientId": CLIENT_ID,
                "status": "published",
                "engagement": {"reach": 1200, "likes": 80},
                "content": "Top post",
            }
        )
    ).inserted_id

    result = await emit_flow_event(
        db,
        event_type="content.posted",
        client_id=str(CLIENT_ID),
        payload={"postId": str(post_id), "reach": 1200},
    )
    assert result["handled"] is True
    post = await db.social_posts.find_one({"_id": post_id})
    assert post.get("repurposeSuggested") is True


@pytest.mark.asyncio
async def test_flow_d_client_onboarding():
    db = FakeDB()
    await db.sub_accounts.insert_one({"_id": SUB_ACCOUNT_ID, "teamId": TEAM_ID, "name": "Demo Agency"})
    await db.clients.insert_one(
        {
            "_id": TEMPLATE_ID,
            "name": "Template Client",
            "teamId": TEAM_ID,
            "status": "active",
        }
    )
    await db.brand_kits.insert_one(
        {
            "clientId": TEMPLATE_ID,
            "primaryColor": "#2A6BFF",
            "fonts": {"heading": "Space Grotesk"},
        }
    )

    with patch("app.services.billing.check_limits_for_client_create", new_callable=AsyncMock):
        new_id, counts = await create_client_from_template(
            db,
            sub_account_id=str(SUB_ACCOUNT_ID),
            template_client_id=str(TEMPLATE_ID),
            team_id=TEAM_ID,
            name="New Onboarded Client",
            industry="Fitness",
            client_type="service",
            contact_email="owner@newclient.in",
            contact_phone="9999999999",
            include_workflows=False,
            include_funnels=False,
            include_content=False,
        )

    client = await db.clients.find_one({"_id": ObjectId(new_id)})
    assert client["status"] == "active"
    assert client.get("onboardingCompletedAt")

    dashboards = await db.custom_dashboards.find({"clientId": ObjectId(new_id)}).to_list(5)
    assert len(dashboards) >= 1

    tasks = await db.tasks.find({"clientId": ObjectId(new_id)}).to_list(5)
    assert len(tasks) >= 1


@pytest.mark.asyncio
async def test_flow_e_briefing_notifies_team():
    db = FakeDB()
    await db.clients.insert_one(
        {"_id": CLIENT_ID, "name": "Briefing Client", "teamId": TEAM_ID}
    )
    await db.users.insert_one(
        {
            "_id": USER_ID,
            "teamId": TEAM_ID,
            "role": "founder",
            "email": "founder@novaro.in",
            "name": "Priya",
        }
    )

    with patch("app.services.notification_service.send_email", new_callable=AsyncMock):
        result = await emit_flow_event(
            db,
            event_type="briefing.generated",
            client_id=str(CLIENT_ID),
            payload={
                "briefingId": str(ObjectId()),
                "proposalCount": 1,
                "actCount": 2,
            },
        )

    assert result["handled"] is True
    assert result["notified"] >= 1
    notes = await db.notifications.find({"type": "daily_briefing"}).to_list(5)
    assert len(notes) >= 1


@pytest.mark.asyncio
async def test_lead_scoring_default_thresholds_seeded():
    db = FakeDB()
    await ensure_default_config(db)
    doc = await db.lead_scoring_config.find_one({"clientId": None})
    assert doc is not None
    assert len(doc.get("thresholds", [])) >= 2
