"""Map predictions to approval-gated AI proposals."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.predictions import DraftActionRequest, DraftActionResponse, PredictionKind
from app.services.ai_proposals import create_proposal
from app.services.predictions.engine import (
    predict_ads,
    predict_churn,
    predict_deals,
    predict_lead_score,
    predict_send_time,
)
from app.utils.crud import get_doc_or_404, parse_object_id


async def _load_prediction(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    kind: PredictionKind,
    entity_id: str | None,
    channel: str | None,
) -> tuple[Any, str]:
    if kind == "lead_score":
        if not entity_id:
            raise ValueError("entityId required for lead_score")
        pred = await predict_lead_score(db, entity_id)
        return pred, client_id or pred.client_id or client_id
    if kind == "deal":
        if not entity_id:
            raise ValueError("entityId required for deal")
        deals = await predict_deals(db, client_id)
        match = next((d for d in deals.items if d.entity_id == entity_id), None)
        if not match:
            deal = await get_doc_or_404(db.deals, entity_id)
            await parse_object_id(client_id)
            if str(deal["clientId"]) != client_id:
                raise ValueError("Deal not in client")
            deals = await predict_deals(db, client_id)
            match = next((d for d in deals.items if d.entity_id == entity_id), None)
        if not match or not match.suggested_action:
            raise ValueError("No draft action for deal")
        return match, client_id
    if kind == "churn":
        pred = await predict_churn(db, client_id)
        return pred, client_id
    if kind == "send_time":
        ch = channel if channel in ("email", "social") else "email"
        pred = await predict_send_time(db, client_id, ch)  # type: ignore[arg-type]
        return pred, client_id
    if kind == "ad_forecast":
        pred = await predict_ads(db, client_id)
        return pred, client_id
    raise ValueError(f"Unknown prediction kind: {kind}")


async def create_draft_from_prediction(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    payload: DraftActionRequest,
) -> DraftActionResponse:
    pred, client_id = await _load_prediction(
        db,
        client_id=payload.client_id,
        kind=payload.prediction_kind,
        entity_id=payload.entity_id,
        channel=payload.channel,
    )
    action = pred.suggested_action
    if not action:
        raise ValueError("Prediction has no suggested draft action")

    label = payload.override_label or action.label
    doc = await create_proposal(
        db,
        client_id=client_id,
        kind=action.proposal_kind,
        label=label,
        payload=action.payload,
        user=user,
        source="predictions",
    )
    return DraftActionResponse(
        proposalId=str(doc["_id"]),
        label=label,
        kind=action.proposal_kind,
        status="pending",
    )
