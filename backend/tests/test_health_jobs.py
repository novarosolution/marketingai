"""Health and scheduler endpoint tests."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_jobs(client: AsyncClient):
    res = await client.get("/health/jobs")
    assert res.status_code == 200
    body = res.json()
    assert "scheduler_enabled" in body
    assert "jobs" in body
    assert body["job_count"] >= 0
