"""Personal Novaro-only chat — teach endpoint and settings."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import Field

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import MongoModel
from app.models.ai import ContextRetrievalItem
from app.services.audit import log_audit
from app.services.novaro_only_chat import teach_novaro_brain

router = APIRouter(prefix="/ai/personal", tags=["personal-chat"])


class PersonalTeachRequest(MongoModel):
    question: str = Field(min_length=3, max_length=2000)
    answer: str = Field(min_length=3, max_length=8000)
    client_id: str | None = Field(default=None, alias="clientId")
    conversation_id: str | None = Field(default=None, alias="conversationId")


class PersonalTeachResponse(MongoModel):
    entry_id: str = Field(alias="entryId")
    message: str = "Saved to Novaro Brain — I'll use this answer next time."


class PersonalSettingsResponse(MongoModel):
    local_compose_enabled: bool = Field(alias="localComposeEnabled")
    local_compose_configured: bool = Field(alias="localComposeConfigured")
    local_compose_model: str = Field(alias="localComposeModel")
    mode_label: str = Field(default="Novaro Brain only", alias="modeLabel")


@router.post("/teach", response_model=PersonalTeachResponse)
async def teach_personal(
    payload: PersonalTeachRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PersonalTeachResponse:
    """Save a user-taught Q&A to Novaro Brain (RBAC: member+)."""
    entry_id = await teach_novaro_brain(
        db,
        team_id=user["teamId"],
        user_id=user["_id"],
        question=payload.question,
        answer=payload.answer,
        client_id=payload.client_id,
    )
    await log_audit(
        db,
        user=user,
        action="create",
        resource="brain_knowledge",
        resource_id=entry_id,
        client_id=payload.client_id,
        meta={"source": "personal_teach", "conversationId": payload.conversation_id},
    )
    return PersonalTeachResponse(entryId=entry_id)


@router.get("/settings", response_model=PersonalSettingsResponse)
async def personal_settings(
    _user: dict = Depends(get_current_user),
) -> PersonalSettingsResponse:
    from app.config import settings

    configured = bool(settings.novaro_local_compose_url.strip())
    return PersonalSettingsResponse(
        localComposeEnabled=settings.novaro_local_compose_enabled and configured,
        localComposeConfigured=configured,
        localComposeModel=settings.novaro_local_compose_model,
    )
