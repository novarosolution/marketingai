"""Per-client resource limit enforcement."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bson import ObjectId

from app.models.billing import PlanLimits
from app.services.billing import check_client_resource_limits, per_client_caps


def test_per_client_caps_fair_share():
    limits = PlanLimits(
        maxClients=5,
        maxWorkflows=50,
        maxFunnels=20,
        maxAiCallsMonthly=500,
        maxTeamMembers=3,
    )
    caps = per_client_caps(limits)
    assert caps["maxWorkflows"] == 10
    assert caps["maxFunnels"] == 4
    assert caps["maxAiCallsMonthly"] == 100


@pytest.mark.asyncio
async def test_check_client_resource_limits_blocks_at_cap():
    from fastapi import HTTPException

    mock_db = MagicMock()
    mock_db.workflows.count_documents = AsyncMock(return_value=10)
    mock_db.funnels.count_documents = AsyncMock(return_value=0)
    mock_db.audit_logs.count_documents = AsyncMock(return_value=0)

    sub = MagicMock()
    sub.limits = PlanLimits(
        maxClients=5,
        maxWorkflows=50,
        maxFunnels=20,
        maxAiCallsMonthly=500,
        maxTeamMembers=3,
    )

    with patch(
        "app.services.billing.get_or_create_subscription",
        new_callable=AsyncMock,
        return_value=sub,
    ):
        with pytest.raises(HTTPException) as exc:
            await check_client_resource_limits(
                mock_db, ObjectId(), str(ObjectId()), resource="workflows"
            )
        assert exc.value.status_code == 403
