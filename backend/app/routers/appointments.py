"""Appointment CRUD and calendar listing."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.appointment import AppointmentCreate, AppointmentRead, AppointmentUpdate
from app.models.common import PaginatedResponse, utc_now
from app.services.audit import log_audit
from app.services.google_calendar import delete_calendar_event
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.get("", response_model=PaginatedResponse[AppointmentRead])
async def list_appointments(
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    from_date: datetime | None = Query(None, alias="from"),
    to_date: datetime | None = Query(None, alias="to"),
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[AppointmentRead]:
    query: dict = {"clientId": parse_object_id(client_id)}
    if status_filter:
        query["status"] = status_filter
    if from_date or to_date:
        query["start"] = {}
        if from_date:
            query["start"]["$gte"] = from_date
        if to_date:
            query["start"]["$lte"] = to_date

    docs, total = await paginate(
        db.appointments, query, page, page_size, sort=[("start", 1)]
    )
    return build_paginated_response(docs, total, page, page_size, AppointmentRead)


@router.post("", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    payload: AppointmentCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AppointmentRead:
    from app.services.google_calendar import create_calendar_event

    contact = await get_doc_or_404(db.contacts, payload.contact_id)
    avail = await db.availability.find_one({"clientId": parse_object_id(payload.client_id)})
    event_id = ""
    if avail:
        event_id = await create_calendar_event(
            db,
            client_id=payload.client_id,
            calendar_id=avail.get("googleCalendarId", ""),
            summary=f"{payload.service} — {contact.get('name', '')}",
            start=payload.start.isoformat(),
            end=payload.end.isoformat(),
        )

    doc = model_to_doc(payload)
    doc["reminderSent"] = False
    doc["googleEventId"] = event_id
    doc["contactName"] = contact.get("name", "")
    doc["createdAt"] = utc_now()
    result = await db.appointments.insert_one(doc)
    created = await get_doc_or_404(db.appointments, str(result.inserted_id))
    await log_audit(
        db,
        user=user,
        action="create",
        resource="appointments",
        resource_id=str(result.inserted_id),
        client_id=payload.client_id,
    )
    return AppointmentRead.model_validate(created)


@router.patch("/{appointment_id}", response_model=AppointmentRead)
async def update_appointment(
    appointment_id: str,
    payload: AppointmentUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AppointmentRead:
    existing = await get_doc_or_404(db.appointments, appointment_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if updates:
        await db.appointments.update_one(
            {"_id": parse_object_id(appointment_id)},
            {"$set": updates},
        )
    if updates.get("status") == "cancelled":
        avail = await db.availability.find_one({"clientId": existing["clientId"]})
        await delete_calendar_event(
            db,
            client_id=str(existing["clientId"]),
            calendar_id=(avail or {}).get("googleCalendarId", ""),
            event_id=existing.get("googleEventId", ""),
        )
    doc = await get_doc_or_404(db.appointments, appointment_id)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="appointments",
        resource_id=appointment_id,
        client_id=str(existing.get("clientId", "")),
    )
    return AppointmentRead.model_validate(doc)


@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_appointment(
    appointment_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.appointments, appointment_id)
    avail = await db.availability.find_one({"clientId": existing["clientId"]})
    await delete_calendar_event(
        db,
        client_id=str(existing["clientId"]),
        calendar_id=(avail or {}).get("googleCalendarId", ""),
        event_id=existing.get("googleEventId", ""),
    )
    await db.appointments.update_one(
        {"_id": parse_object_id(appointment_id)},
        {"$set": {"status": "cancelled"}},
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="appointments",
        resource_id=appointment_id,
        meta={"op": "cancel"},
    )
