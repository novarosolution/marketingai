"""Booking settings — availability, services, reminders."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.availability import AvailabilityRead, AvailabilityUpdate, ServiceOption, TimeRange
from app.models.common import utc_now
from app.utils.crud import get_doc_or_404, model_to_doc, parse_object_id

router = APIRouter(prefix="/availability", tags=["availability"])

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

DEFAULT_HOURS = {
    "mon": [{"start": "09:00", "end": "17:00"}],
    "tue": [{"start": "09:00", "end": "17:00"}],
    "wed": [{"start": "09:00", "end": "17:00"}],
    "thu": [{"start": "09:00", "end": "17:00"}],
    "fri": [{"start": "09:00", "end": "17:00"}],
    "sat": [],
    "sun": [],
}


def _slug_from_client(client: dict) -> str:
    name = client.get("name", "client").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", name).strip("-")[:30]
    return slug or "booking"


async def ensure_availability(db: AsyncIOMotorDatabase, client_id: str) -> dict:
    client_oid = parse_object_id(client_id)
    doc = await db.availability.find_one({"clientId": client_oid})
    if doc:
        return doc
    client = await get_doc_or_404(db.clients, client_id)
    now = utc_now()
    slug = _slug_from_client(client)
    base = slug
    n = 1
    while await db.availability.find_one({"bookingSlug": slug}):
        slug = f"{base}-{n}"
        n += 1
    doc = {
        "clientId": client_oid,
        "bookingSlug": slug,
        "timezone": "Asia/Kolkata",
        "slotDurationMinutes": 30,
        "bufferMinutes": 15,
        "reminderHoursBefore": 24,
        "reminderChannels": ["whatsapp", "sms"],
        "services": [
            {"name": "Consultation", "durationMinutes": 30},
            {"name": "Strategy call", "durationMinutes": 45},
        ],
        "weeklyHours": DEFAULT_HOURS,
        "enabled": True,
        "googleCalendarId": "primary",
        "updatedAt": now,
    }
    result = await db.availability.insert_one(doc)
    doc["_id"] = result.inserted_id
    return doc


@router.get("", response_model=AvailabilityRead)
async def get_availability(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> AvailabilityRead:
    doc = await ensure_availability(db, client_id)
    return AvailabilityRead.model_validate(doc)


@router.patch("", response_model=AvailabilityRead)
async def update_availability(
    payload: AvailabilityUpdate,
    client_id: str = Query(..., alias="clientId"),
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AvailabilityRead:
    doc = await ensure_availability(db, client_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if "bookingSlug" in updates:
        slug = updates["bookingSlug"].lower().strip()
        if not SLUG_RE.match(slug):
            raise HTTPException(status_code=400, detail="Invalid booking slug")
        taken = await db.availability.find_one(
            {"bookingSlug": slug, "_id": {"$ne": doc["_id"]}}
        )
        if taken:
            raise HTTPException(status_code=409, detail="Slug already in use")
        updates["bookingSlug"] = slug
    updates["updatedAt"] = utc_now()
    await db.availability.update_one({"_id": doc["_id"]}, {"$set": updates})
    updated = await get_doc_or_404(db.availability, str(doc["_id"]))
    return AvailabilityRead.model_validate(updated)
