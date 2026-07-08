"""LEARN phase — persist answers and interaction metadata to Brain."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.brain.router import persist_escalated_answer


async def learn_from_answer(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    client_id: str | None,
    feature: str,
    prompt: str,
    response: str,
    trace: dict[str, Any],
    route: str = "orchestrator",
    skip: bool = False,
) -> dict[str, Any]:
    """Store external answers to Brain when appropriate."""
    if skip:
        return trace
    if trace.get("brainStored") or trace.get("mode") == "brain":
        return trace
    if not trace.get("externalCall") and trace.get("finalProvider") == "novaro_brain":
        return trace
    if not response or len(response.strip()) < 20:
        return trace

    return await persist_escalated_answer(
        db,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        feature=feature,
        prompt=prompt,
        response=response,
        trace=trace,
        route=route,
    )
