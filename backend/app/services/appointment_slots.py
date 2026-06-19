"""Compute bookable time slots from availability rules."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, time

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id

DAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _parse_time(s: str) -> time:
    h, m = s.split(":")[:2]
    return time(int(h), int(m))


def _service_duration(availability: dict, service_name: str) -> int:
    for svc in availability.get("services") or []:
        if svc.get("name") == service_name:
            return int(svc.get("durationMinutes", 30))
    return int(availability.get("slotDurationMinutes", 30))


async def get_available_slots(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    availability: dict,
    day: date,
    service: str,
) -> list[datetime]:
    dow = DAY_KEYS[day.weekday()]
    ranges = (availability.get("weeklyHours") or {}).get(dow) or []
    if not ranges:
        return []

    duration = timedelta(minutes=_service_duration(availability, service))
    buffer = timedelta(minutes=int(availability.get("bufferMinutes", 15)))
    slot_step = timedelta(minutes=int(availability.get("slotDurationMinutes", 30)))

    client_oid = parse_object_id(client_id)
    day_start = datetime.combine(day, time.min, tzinfo=UTC)
    day_end = day_start + timedelta(days=1)

    booked = await db.appointments.find(
        {
            "clientId": client_oid,
            "status": {"$nin": ["cancelled"]},
            "start": {"$gte": day_start, "$lt": day_end},
        }
    ).to_list(200)

    blocked: list[tuple[datetime, datetime]] = []
    for appt in booked:
        s = appt["start"]
        e = appt["end"]
        if s.tzinfo is None:
            s = s.replace(tzinfo=UTC)
        if e.tzinfo is None:
            e = e.replace(tzinfo=UTC)
        blocked.append((s - buffer, e + buffer))

    now = datetime.now(UTC)
    slots: list[datetime] = []

    for rng in ranges:
        start_t = _parse_time(rng.get("start", "09:00"))
        end_t = _parse_time(rng.get("end", "17:00"))
        cursor = datetime.combine(day, start_t, tzinfo=UTC)
        window_end = datetime.combine(day, end_t, tzinfo=UTC)

        while cursor + duration <= window_end:
            slot_end = cursor + duration
            overlap = any(not (slot_end <= bs or cursor >= be) for bs, be in blocked)
            if not overlap and cursor > now:
                slots.append(cursor)
            cursor += slot_step

    return slots
