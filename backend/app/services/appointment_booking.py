"""Public booking flow — contact upsert + appointment creation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.appointment_slots import _service_duration, get_available_slots
from app.services.google_calendar import create_calendar_event
from app.utils.crud import parse_object_id


async def get_availability_by_slug(db: AsyncIOMotorDatabase, slug: str) -> dict:
    doc = await db.availability.find_one({"bookingSlug": slug.lower(), "enabled": True})
    if not doc:
        raise HTTPException(status_code=404, detail="Booking page not found")
    return doc


async def upsert_booking_contact(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    name: str,
    email: str,
    phone: str,
) -> str:
    client_oid = parse_object_id(client_id)
    now = utc_now()
    query: dict = {"clientId": client_oid}
    if email:
        query["email"] = email.lower()
    elif phone:
        query["phone"] = phone
    else:
        raise HTTPException(status_code=400, detail="Email or phone required")

    existing = await db.contacts.find_one(query)
    if existing:
        await db.contacts.update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "name": name or existing.get("name"),
                    "phone": phone or existing.get("phone"),
                    "whatsapp": phone or existing.get("whatsapp"),
                    "lastActivityAt": now,
                }
            },
        )
        return str(existing["_id"])

    result = await db.contacts.insert_one(
        {
            "clientId": client_oid,
            "name": name,
            "email": email.lower() if email else "",
            "phone": phone,
            "whatsapp": phone,
            "source": "booking",
            "tags": ["booking"],
            "lifecycleStage": "lead",
            "score": 0,
            "marketingConsent": True,
            "whatsappConsent": True,
            "smsConsent": True,
            "lastActivityAt": now,
            "createdAt": now,
        }
    )
    return str(result.inserted_id)


async def book_appointment(
    db: AsyncIOMotorDatabase,
    *,
    slug: str,
    name: str,
    email: str,
    phone: str,
    service: str,
    start: datetime,
    consent: bool,
) -> dict:
    if not consent:
        raise HTTPException(status_code=400, detail="Consent required (DPDP)")

    availability = await get_availability_by_slug(db, slug)
    client_id = str(availability["clientId"])

    if start.tzinfo is None:
        start = start.replace(tzinfo=UTC)
    day = start.date()
    slots = await get_available_slots(
        db, client_id=client_id, availability=availability, day=day, service=service
    )
    if not any(abs((s - start).total_seconds()) < 60 for s in slots):
        raise HTTPException(status_code=409, detail="Slot no longer available")

    duration = timedelta(minutes=_service_duration(availability, service))
    end = start + duration

    contact_id = await upsert_booking_contact(
        db, client_id=client_id, name=name, email=email, phone=phone
    )

    event_id = await create_calendar_event(
        db,
        client_id=client_id,
        calendar_id=availability.get("googleCalendarId", ""),
        summary=f"{service} — {name}",
        start=start.isoformat(),
        end=end.isoformat(),
        description=f"Booked via /book/{slug}",
    )

    now = utc_now()
    doc = {
        "clientId": parse_object_id(client_id),
        "contactId": parse_object_id(contact_id),
        "service": service,
        "start": start,
        "end": end,
        "status": "confirmed",
        "reminderSent": False,
        "googleEventId": event_id,
        "contactName": name,
        "createdAt": now,
    }
    result = await db.appointments.insert_one(doc)
    doc["_id"] = result.inserted_id

    await db.activities.insert_one(
        {
            "contactId": parse_object_id(contact_id),
            "type": "note",
            "body": f"Appointment booked: {service} at {start.isoformat()}",
            "by": "Booking page",
            "at": now,
        }
    )

    from app.services.flow_orchestrator import emit_flow_event

    await emit_flow_event(
        db,
        event_type="appointment.booked",
        client_id=client_id,
        contact_id=contact_id,
        payload={
            "appointmentId": str(result.inserted_id),
            "service": service,
            "start": start.isoformat(),
        },
    )
    return doc
