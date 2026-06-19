"""Google Calendar sync for appointments (OAuth stub + mock)."""

from __future__ import annotations

import logging
import uuid

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.services.crypto import decrypt_token
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

CALENDAR_API = "https://www.googleapis.com/calendar/v3"


async def _get_access_token(db: AsyncIOMotorDatabase, client_id: str) -> str | None:
    client_oid = parse_object_id(client_id)
    integration = await db.integrations.find_one(
        {"clientId": client_oid, "provider": "google_ads", "status": "connected"}
    )
    if not integration:
        return None
    refresh = decrypt_token(integration.get("refreshToken", ""))
    if not refresh:
        return decrypt_token(integration.get("accessToken", ""))
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh,
                "grant_type": "refresh_token",
            },
        )
        if res.status_code >= 400:
            return None
        return res.json().get("access_token")


async def create_calendar_event(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    calendar_id: str,
    summary: str,
    start: str,
    end: str,
    description: str = "",
) -> str:
    token = await _get_access_token(db, client_id)
    cal = calendar_id or "primary"
    if token and settings.google_client_id:
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"{CALENDAR_API}/calendars/{cal}/events",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "summary": summary,
                    "description": description,
                    "start": {"dateTime": start, "timeZone": "Asia/Kolkata"},
                    "end": {"dateTime": end, "timeZone": "Asia/Kolkata"},
                },
            )
            if res.status_code < 400:
                return res.json().get("id", "")

    event_id = f"mock-{uuid.uuid4().hex[:12]}"
    logger.info("Mock calendar event %s for client %s", event_id, client_id)
    return event_id


async def delete_calendar_event(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    calendar_id: str,
    event_id: str,
) -> None:
    if not event_id or event_id.startswith("mock-"):
        return
    token = await _get_access_token(db, client_id)
    if not token:
        return
    cal = calendar_id or "primary"
    async with httpx.AsyncClient(timeout=30) as client:
        await client.delete(
            f"{CALENDAR_API}/calendars/{cal}/events/{event_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
