"""Invoices router tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID


@pytest.mark.asyncio
async def test_list_invoices(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.invoices.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/invoices?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_invoice_stats(client: AsyncClient, auth_override, mock_db):
    with patch(
        "app.routers.invoices.get_invoice_stats",
        new_callable=AsyncMock,
        return_value={
            "totalOutstanding": 0,
            "totalPaidMonth": 0,
            "overdueCount": 0,
            "draftCount": 0,
            "sentCount": 0,
            "paidCount": 0,
            "currency": "INR",
        },
    ):
        res = await client.get(f"/api/invoices/stats?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_list_estimates(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.estimates.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/estimates?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
