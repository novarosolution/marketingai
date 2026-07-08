"""AI output quality guardrails API."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.ai_guardrails import (
    GuardrailCheckRequest,
    GuardrailFixRequest,
    GuardrailFixResponse,
    GuardrailReport,
)
from app.models.ai_settings import AISettingsUpdate, GuardrailSettingsUpdate
from app.services.ai_client_context import prepare_client_ai
from app.services.ai_guardrails.fix import fix_guardrail_output
from app.services.ai_guardrails.runner import default_guardrail_features, run_guardrails_on_output
from app.services.ai_settings_service import get_team_ai_settings, update_team_ai_settings
from app.services.audit import log_audit

router = APIRouter(prefix="/ai/guardrails", tags=["ai-guardrails"])


@router.post("/check", response_model=GuardrailReport)
async def check_output(
    payload: GuardrailCheckRequest,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GuardrailReport:
    context_used = None
    if payload.client_id:
        pkg = await prepare_client_ai(db, payload.client_id, include_metrics=False)
        context_used = pkg.context_used

    return await run_guardrails_on_output(
        db,
        team_id=user["teamId"],
        feature=payload.feature,
        output_text=payload.text,
        client_id=payload.client_id,
        context_used=context_used,
        content_type=payload.content_type,
    )


@router.post("/fix", response_model=GuardrailFixResponse)
async def fix_output(
    payload: GuardrailFixRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GuardrailFixResponse:
    return await fix_guardrail_output(
        db,
        team_id=user["teamId"],
        user_id=user.get("_id"),
        payload=payload,
    )


@router.get("/config")
async def get_guardrail_config(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    settings = await get_team_ai_settings(db, user["teamId"])
    raw = settings.model_dump(by_alias=True)
    return {
        "guardrailsEnabled": raw.get("guardrailsEnabled", True),
        "guardrailFeatures": raw.get("guardrailFeatures") or default_guardrail_features(),
    }


@router.put("/config")
async def update_guardrail_config(
    payload: GuardrailSettingsUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    update = AISettingsUpdate(
        guardrailsEnabled=payload.guardrails_enabled,
        guardrailFeatures=payload.guardrail_features,
    )
    await update_team_ai_settings(db, user["teamId"], update)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="ai_guardrails",
        resource_id=str(user["teamId"]),
    )
    settings = await get_team_ai_settings(db, user["teamId"])
    raw = settings.model_dump(by_alias=True)
    return {
        "guardrailsEnabled": raw.get("guardrailsEnabled", True),
        "guardrailFeatures": raw.get("guardrailFeatures") or default_guardrail_features(),
    }
