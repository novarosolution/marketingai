"""Funnel step event tracking and conversion stats."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.models.funnel import FunnelStats, FunnelStepStats
from app.utils.crud import parse_object_id


async def record_funnel_event(
    db: AsyncIOMotorDatabase,
    *,
    funnel_id: str,
    client_id: str,
    step_index: int,
    session_id: str,
    event: str = "view",
    contact_id: str | None = None,
) -> None:
    doc: dict = {
        "funnelId": parse_object_id(funnel_id),
        "clientId": parse_object_id(client_id),
        "stepIndex": step_index,
        "sessionId": session_id,
        "event": event,
        "at": utc_now(),
    }
    if contact_id:
        doc["contactId"] = parse_object_id(contact_id)
    await db.funnel_events.insert_one(doc)


async def track_step_by_ref(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    step_type: str,
    ref: str,
    session_id: str,
    event: str = "complete",
    contact_id: str | None = None,
) -> None:
    """Record completion for any funnel step matching type + ref."""
    if not ref:
        return
    async for funnel in db.funnels.find({"clientId": parse_object_id(client_id)}):
        for idx, step in enumerate(funnel.get("steps", [])):
            if step.get("type") == step_type and step.get("ref") == ref:
                await record_funnel_event(
                    db,
                    funnel_id=str(funnel["_id"]),
                    client_id=client_id,
                    step_index=idx,
                    session_id=session_id,
                    event=event,
                    contact_id=contact_id,
                )


async def compute_funnel_stats(
    db: AsyncIOMotorDatabase, funnel: dict
) -> FunnelStats:
    fid = funnel["_id"]
    steps = funnel.get("steps", [])
    client_id = str(funnel["clientId"])
    funnel_id = str(fid)

    entered_counts: list[int] = []
    completed_counts: list[int] = []

    for idx in range(len(steps)):
        base_query = {"funnelId": fid, "stepIndex": idx}
        entered_sessions = await db.funnel_events.distinct(
            "sessionId", {**base_query, "event": {"$in": ["view", "complete"]}}
        )
        completed_sessions = await db.funnel_events.distinct(
            "sessionId", {**base_query, "event": "complete"}
        )
        entered_counts.append(len(entered_sessions))
        completed_counts.append(len(completed_sessions))

    step_stats: list[FunnelStepStats] = []
    start_entered = entered_counts[0] if entered_counts else 0

    for idx, step in enumerate(steps):
        entered = entered_counts[idx] if idx < len(entered_counts) else 0
        completed = completed_counts[idx] if idx < len(completed_counts) else 0
        prev_entered = entered_counts[idx - 1] if idx > 0 else None
        conv_prev = (
            round(entered / prev_entered * 100, 1)
            if prev_entered and prev_entered > 0
            else None
        )
        conv_start = (
            round(entered / start_entered * 100, 1) if start_entered > 0 else 0.0
        )
        step_stats.append(
            FunnelStepStats(
                index=idx,
                type=step.get("type", "page"),
                ref=step.get("ref", ""),
                label=step.get("label") or step.get("type", "step").title(),
                entered=entered,
                completed=completed,
                conversionFromPrevious=conv_prev,
                conversionFromStart=conv_start,
            )
        )

    last_entered = entered_counts[-1] if entered_counts else 0
    overall = (
        round(last_entered / start_entered * 100, 1)
        if start_entered > 0 and last_entered
        else 0.0
    )

    return FunnelStats(
        funnelId=funnel_id,
        clientId=client_id,
        name=funnel.get("name", ""),
        steps=step_stats,
        overallConversion=overall,
    )
