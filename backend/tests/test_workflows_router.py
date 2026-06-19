"""Workflows router tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID

WORKFLOW_ID = ObjectId()
SAMPLE_WORKFLOW = {
    "_id": WORKFLOW_ID,
    "clientId": TEST_CLIENT_ID,
    "name": "Lead Nurture",
    "trigger": {"type": "new_contact", "config": {}},
    "steps": [
        {"id": "s1", "type": "action", "label": "Tag", "config": {"action": "add_tag", "tag": "auto"}},
    ],
    "active": True,
    "createdAt": datetime.now(UTC),
}


@pytest.mark.asyncio
async def test_list_workflows_empty(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.workflows.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/workflows?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
    assert res.json()["items"] == []


@pytest.mark.asyncio
async def test_create_workflow(client: AsyncClient, auth_override, mock_db):
    mock_db.workflows.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=WORKFLOW_ID)
    )
    mock_db.workflow_enrollments.count_documents = AsyncMock(return_value=0)
    with patch("app.routers.workflows.log_audit", new_callable=AsyncMock):
        with patch(
            "app.routers.workflows.get_doc_or_404",
            new_callable=AsyncMock,
            return_value=SAMPLE_WORKFLOW,
        ):
            res = await client.post(
                "/api/workflows",
                json={
                    "clientId": str(TEST_CLIENT_ID),
                    "name": "Lead Nurture",
                    "trigger": {"type": "new_contact", "config": {}},
                    "steps": [],
                    "active": True,
                },
            )
    assert res.status_code == 201
    assert res.json()["name"] == "Lead Nurture"


@pytest.mark.asyncio
async def test_manual_enroll(client: AsyncClient, auth_override):
    enrollment_id = ObjectId()
    with (
        patch(
            "app.routers.workflows.enroll_contact",
            new_callable=AsyncMock,
            return_value=str(enrollment_id),
        ),
        patch("app.routers.workflows.log_audit", new_callable=AsyncMock),
        patch(
            "app.routers.workflows.get_doc_or_404",
            new_callable=AsyncMock,
            return_value={
                "_id": enrollment_id,
                "workflowId": WORKFLOW_ID,
                "clientId": TEST_CLIENT_ID,
                "contactId": ObjectId(),
                "status": "active",
                "currentStepIndex": 0,
                "startedAt": datetime.now(UTC),
                "updatedAt": datetime.now(UTC),
                "logs": [],
            },
        ),
    ):
        res = await client.post(
            f"/api/workflows/{WORKFLOW_ID}/enroll/{ObjectId()}"
        )
    assert res.status_code == 200
