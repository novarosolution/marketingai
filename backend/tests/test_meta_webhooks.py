"""Meta webhook handler tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId

from app.services.meta_webhooks import _process_leadgen, _process_whatsapp_messages, process_meta_webhook
from tests.fake_mongo import FakeDB

CLIENT_ID = ObjectId()
PAGE_ID = "page123"
CONTACT_ID = ObjectId()


@pytest.mark.asyncio
async def test_process_whatsapp_messages_unknown_contact():
    db = FakeDB()
    with patch(
        "app.services.meta_webhooks.find_contact_by_phone",
        new_callable=AsyncMock,
        return_value=None,
    ):
        count = await _process_whatsapp_messages(
            db,
            {
                "messages": [
                    {"type": "text", "from": "919876543210", "text": {"body": "Hi"}, "id": "m1"}
                ]
            },
        )
    assert count == 0


@pytest.mark.asyncio
async def test_process_whatsapp_messages_inbound():
    db = FakeDB()
    contact = {"_id": CONTACT_ID, "clientId": CLIENT_ID}
    with (
        patch(
            "app.services.meta_webhooks.find_contact_by_phone",
            new_callable=AsyncMock,
            return_value=contact,
        ),
        patch(
            "app.services.meta_webhooks.handle_inbound",
            new_callable=AsyncMock,
        ) as inbound,
    ):
        count = await _process_whatsapp_messages(
            db,
            {
                "messages": [
                    {"type": "text", "from": "919876543210", "text": {"body": "Hello"}, "id": "m1"}
                ]
            },
        )
    assert count == 1
    inbound.assert_awaited_once()


@pytest.mark.asyncio
async def test_process_leadgen_creates_contact():
    db = FakeDB()
    account = {
        "_id": ObjectId(),
        "clientId": CLIENT_ID,
        "platform": "fb",
        "pageId": PAGE_ID,
        "accessToken": "enc-token",
    }
    db.social_accounts = MagicMock()
    db.social_accounts.find_one = AsyncMock(return_value=account)
    db.contacts = MagicMock()
    db.contacts.find_one = AsyncMock(return_value=None)
    db.contacts.insert_one = AsyncMock(return_value=MagicMock(inserted_id=CONTACT_ID))
    db.meta_leads = MagicMock()
    db.meta_leads.insert_one = AsyncMock()

    with (
        patch("app.services.meta_webhooks.decrypt_token", return_value="page-token"),
        patch(
            "app.services.meta_webhooks._fetch_lead",
            new_callable=AsyncMock,
            return_value={
                "field_data": [
                    {"name": "full_name", "values": ["Raj"]},
                    {"name": "email", "values": ["raj@test.in"]},
                    {"name": "phone_number", "values": ["9876543210"]},
                ]
            },
        ),
    ):
        ok = await _process_leadgen(
            db,
            {"leadgen_id": "lead1", "page_id": PAGE_ID, "form_id": "form1"},
        )
    assert ok is True
    db.contacts.insert_one.assert_awaited_once()


@pytest.mark.asyncio
async def test_process_meta_webhook_leadgen_field():
    db = FakeDB()
    with patch(
        "app.services.meta_webhooks._process_leadgen",
        new_callable=AsyncMock,
        return_value=True,
    ) as lead:
        result = await process_meta_webhook(
            db,
            {"entry": [{"changes": [{"field": "leadgen", "value": {"leadgen_id": "l1"}}]}]},
        )
    assert result["leads"] == 1
    lead.assert_awaited_once()
