"""Predictive intelligence API."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.predictions import (
    AdForecastPrediction,
    ChurnPrediction,
    DealPredictionItem,
    DealsPredictionResponse,
    DraftActionRequest,
    DraftActionResponse,
    LeadScorePrediction,
    SendTimePrediction,
)
from app.services.client_access import assert_client_in_team
from app.services.predictions.drafts import create_draft_from_prediction
from app.services.predictions.engine import (
    predict_ads,
    predict_churn,
    predict_deals,
    predict_lead_score,
    predict_send_time,
)
from app.services.predictions.narrative import enrich_prediction_narrative
from app.utils.crud import get_doc_or_404, parse_object_id

router = APIRouter(prefix="/predictions", tags=["predictions"])


async def _assert_contact_access(db, user, contact_id: str) -> dict:
    contact = await get_doc_or_404(db.contacts, contact_id)
    await assert_client_in_team(db, user, str(contact["clientId"]))
    return contact


@router.get("/leads/{contact_id}", response_model=LeadScorePrediction)
async def get_lead_prediction(
    contact_id: str,
    include_narrative: bool = Query(True, alias="includeNarrative"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> LeadScorePrediction:
    contact = await _assert_contact_access(db, user, contact_id)
    pred = await predict_lead_score(db, contact_id)
    if include_narrative:
        pred = await enrich_prediction_narrative(
            db,
            team_id=user.get("teamId"),
            client_id=str(contact["clientId"]),
            user_id=user.get("_id"),
            prediction=pred,
        )
    return pred


@router.get("/deals", response_model=DealsPredictionResponse)
async def get_deals_predictions(
    client_id: str = Query(..., alias="clientId"),
    include_narrative: bool = Query(True, alias="includeNarrative"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealsPredictionResponse:
    await assert_client_in_team(db, user, client_id)
    result = await predict_deals(db, client_id)
    if include_narrative and result.items:
        enriched: list[DealPredictionItem] = []
        for item in result.items[:8]:
            enriched.append(
                await enrich_prediction_narrative(
                    db,
                    team_id=user.get("teamId"),
                    client_id=client_id,
                    user_id=user.get("_id"),
                    prediction=item,
                )
            )
        result.items = enriched + result.items[len(enriched) :]
    return result


@router.get("/churn", response_model=ChurnPrediction)
async def get_churn_prediction(
    client_id: str = Query(..., alias="clientId"),
    include_narrative: bool = Query(True, alias="includeNarrative"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ChurnPrediction:
    await assert_client_in_team(db, user, client_id)
    pred = await predict_churn(db, client_id)
    if include_narrative:
        pred = await enrich_prediction_narrative(
            db,
            team_id=user.get("teamId"),
            client_id=client_id,
            user_id=user.get("_id"),
            prediction=pred,
        )
    return pred


@router.get("/send-time", response_model=SendTimePrediction)
async def get_send_time_prediction(
    client_id: str = Query(..., alias="clientId"),
    channel: Literal["email", "social"] = Query("email"),
    include_narrative: bool = Query(True, alias="includeNarrative"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SendTimePrediction:
    await assert_client_in_team(db, user, client_id)
    pred = await predict_send_time(db, client_id, channel)
    if include_narrative:
        pred = await enrich_prediction_narrative(
            db,
            team_id=user.get("teamId"),
            client_id=client_id,
            user_id=user.get("_id"),
            prediction=pred,
        )
    return pred


@router.get("/ads", response_model=AdForecastPrediction)
async def get_ads_prediction(
    client_id: str = Query(..., alias="clientId"),
    include_narrative: bool = Query(True, alias="includeNarrative"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AdForecastPrediction:
    await assert_client_in_team(db, user, client_id)
    pred = await predict_ads(db, client_id)
    if include_narrative:
        pred = await enrich_prediction_narrative(
            db,
            team_id=user.get("teamId"),
            client_id=client_id,
            user_id=user.get("_id"),
            prediction=pred,
        )
    return pred


@router.post("/draft-action", response_model=DraftActionResponse)
async def draft_prediction_action(
    payload: DraftActionRequest,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DraftActionResponse:
    await assert_client_in_team(db, user, payload.client_id)
    try:
        return await create_draft_from_prediction(db, user=user, payload=payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
