"""Multi-AI compare and merge API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.ai_settings import (
    AICompareImageRequest,
    AICompareTextRequest,
    AICompareTextResponse,
    AIMergeRequest,
    AIMergeResponse,
    AIProviderOverrideUpdate,
    AITaskRecommendation,
)
from app.services.ai_client_context import build_client_system, prepare_client_ai
from app.services.ai_compare import compare_image_models, compare_text_models, merge_text_results
from app.services.ai_settings_service import get_team_ai_settings, update_team_ai_settings
from app.services.ai_task_routing import get_task_routing
from app.services.audit import log_audit
from app.models.ai_settings import AISettingsUpdate

router = APIRouter(prefix="/ai", tags=["ai-compare"])


@router.get("/routing/{feature}", response_model=AITaskRecommendation)
async def get_task_recommendation(
    feature: str,
    _user: dict = Depends(require_role("member")),
) -> AITaskRecommendation:
    r = get_task_routing(feature)
    return AITaskRecommendation(
        feature=feature,
        recommendedLabel=r.recommended_label,
        recommendedReason=r.recommended_reason,
        defaultMode=r.default_mode,
        draftProviders=list(r.draft_providers),
    )


@router.put("/provider-override")
async def set_provider_override(
    payload: AIProviderOverrideUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    updated = await update_team_ai_settings(
        db,
        user["teamId"],
        AISettingsUpdate(featureProviderOverrides={payload.feature: payload.provider}),
    )
    await log_audit(
        db, user=user, action="update", resource="ai_settings",
        resource_id=payload.feature,
        meta={"provider": payload.provider},
    )
    return {"feature": payload.feature, "provider": payload.provider}


@router.get("/provider-override/{feature}")
async def get_provider_override(
    feature: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    settings = await get_team_ai_settings(db, user["teamId"])
    return {
        "feature": feature,
        "provider": settings.feature_provider_overrides.get(feature, "auto"),
    }


@router.post("/compare/text", response_model=AICompareTextResponse)
async def compare_text(
    payload: AICompareTextRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AICompareTextResponse:
    system = payload.system
    if payload.client_id:
        pkg = await prepare_client_ai(db, payload.client_id)
        system = build_client_system("", pkg) + ("\n\n" + payload.system if payload.system else "")

    data = await compare_text_models(
        db,
        prompt=payload.prompt,
        system=system,
        providers=payload.providers,
        max_tokens=payload.max_tokens,
        feature=payload.feature,
        team_id=user["teamId"],
        client_id=payload.client_id,
        user_id=user.get("_id"),
    )
    return AICompareTextResponse.model_validate(data)


@router.post("/compare/merge", response_model=AIMergeResponse)
async def merge_compare_results(
    payload: AIMergeRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AIMergeResponse:
    system = payload.system
    if payload.client_id:
        pkg = await prepare_client_ai(db, payload.client_id)
        system = build_client_system("", pkg) + ("\n\n" + payload.system if payload.system else "")

    data = await merge_text_results(
        db,
        drafts=payload.drafts,
        prompt=payload.prompt,
        system=system,
        feature=payload.feature,
        team_id=user["teamId"],
        client_id=payload.client_id,
        user_id=user.get("_id"),
    )
    return AIMergeResponse.model_validate(data)


@router.post("/compare/images")
async def compare_images(
    payload: AICompareImageRequest,
    user: dict = Depends(require_role("member")),
) -> dict:
    return await compare_image_models(
        prompt=payload.prompt,
        providers=payload.providers,
        width=payload.width,
        height=payload.height,
    )
