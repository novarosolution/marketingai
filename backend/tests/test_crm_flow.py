"""CRM cross-module flow: form submit → contact + activity + score."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId

from app.services.form_submit import process_form_submit
from tests.test_flows import CLIENT_ID, _sample_form, _setup_flow_a_db


@pytest.mark.asyncio
async def test_crm_form_submit_creates_contact_with_utm_and_activity():
    """Form submission lands in CRM with UTM tags and timeline activity."""
    db = await _setup_flow_a_db_for_test()

    with patch("app.services.workflow_engine.send_outbound", new_callable=AsyncMock):
        contact_id, _ = await process_form_submit(
            db,
            form=_sample_form(),
            data={"name": "CRM Flow Lead", "email": "crmflow@demo.in", "phone": "9876501234"},
            consent_given=True,
            source="form",
            utm={"source": "google", "medium": "cpc", "campaign": "brand"},
        )

    contact = await db.contacts.find_one({"_id": ObjectId(contact_id)})
    assert contact is not None
    assert contact["name"] == "CRM Flow Lead"
    assert contact["lifecycleStage"] == "mql"
    assert contact["score"] >= 15
    assert "utm:google" in contact["tags"]

    activities = await db.activities.find({"contactId": ObjectId(contact_id)}).to_list(20)
    assert len(activities) >= 1


async def _setup_flow_a_db_for_test():
    from tests.fake_mongo import FakeDB

    db = FakeDB()
    await _setup_flow_a_db(db)
    return db
