"""Funnel tracking service unit tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from bson import ObjectId

from app.services.funnel_tracking import compute_funnel_stats
from app.services.funnel_validation import (
    validate_funnel_name,
    validate_funnel_steps,
)
from tests.conftest import TEST_CLIENT_ID

FUNNEL_ID = ObjectId()


@pytest.mark.asyncio
async def test_compute_funnel_stats():
    funnel = {
        "_id": FUNNEL_ID,
        "clientId": TEST_CLIENT_ID,
        "name": "Test",
        "steps": [
            {"id": "s1", "type": "page", "ref": "lp", "label": "Landing"},
            {"id": "s2", "type": "form", "ref": "f1", "label": "Form"},
        ],
    }
    mock_db = MagicMock()
    mock_db.funnel_events.distinct = AsyncMock(
        side_effect=[
            ["a", "b", "c"],  # step 0 entered
            ["a"],  # step 0 completed
            ["a", "b"],  # step 1 entered
            ["a"],  # step 1 completed
        ]
    )

    stats = await compute_funnel_stats(mock_db, funnel)

    assert stats.name == "Test"
    assert len(stats.steps) == 2
    assert stats.steps[0].entered == 3
    assert stats.steps[0].completed == 1
    assert stats.steps[1].conversion_from_previous == pytest.approx(66.7, abs=0.1)
    assert stats.overall_conversion == pytest.approx(66.7, abs=0.1)


def test_validate_funnel_name_rejects_blank():
    with pytest.raises(Exception) as exc:
        validate_funnel_name("   ")
    assert exc.value.status_code == 422


def test_validate_funnel_steps_requires_ref():
    with pytest.raises(Exception) as exc:
        validate_funnel_steps([{"id": "s1", "type": "page", "ref": ""}])
    assert exc.value.status_code == 422
