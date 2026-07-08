"""Appointments router tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID


@pytest.mark.asyncio
async def test_list_appointments(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.appointments.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/appointments?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_public_booking_not_found(client: AsyncClient, mock_db):
    with patch(
        "app.routers.public.get_availability_by_slug",
        side_effect=__import__("fastapi").HTTPException(status_code=404, detail="missing"),
    ):
        res = await client.get("/api/public/booking/missing-slug")
    assert res.status_code == 404
