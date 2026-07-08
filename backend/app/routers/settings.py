"""Settings: team RBAC, notification prefs, API keys, webhooks."""

from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import CurrentUser, require_role
from app.models.common import utc_now
from app.models.settings import (
    ApiKeyCreate,
    ApiKeyCreated,
    ApiKeyRead,
    NotificationPrefs,
    TeamInviteRequest,
    TeamMemberUpdate,
    WebhookConfig,
    WebhookConfigRead,
)
from app.models.user import UserRead
from app.models.ai_settings import AISettings, AISettingsUpdate, AIUsageSummary, AIProviderStatus, CascadeTrace, AIFeatureModeEntry
from app.models.agency_branding import AgencyBrandingRead, AgencyBrandingUpdate
from app.services.api_keys import generate_api_key
from app.services.audit import log_audit
from app.services.auth import hash_password
from app.services.ai_settings_service import (
    get_team_ai_settings,
    update_team_ai_settings,
    usage_summary,
    feature_mode_map,
)
from app.services.ai_providers.registry import provider_status_table
from app.services.ai_cascade import cascade_generate_text
from app.services.ai_client_context import ROLE_EMAIL, build_client_system, prepare_client_ai
from app.utils.crud import get_doc_or_404, serialize_doc

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/team", response_model=list[UserRead])
async def list_team(
    current_user: CurrentUser,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[UserRead]:
    docs = await db.users.find({"teamId": current_user["teamId"]}).sort("name", 1).to_list(100)
    return [UserRead.model_validate(serialize_doc(d)) for d in docs]


@router.post("/team/invite", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def invite_team_member(
    payload: TeamInviteRequest,
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserRead:
    if payload.role == "founder" and user.get("role") != "founder":
        raise HTTPException(status_code=403, detail="Only founders can assign founder role")

    existing = await db.users.find_one({"email": payload.email.lower()})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    doc = {
        "name": payload.name,
        "email": payload.email.lower(),
        "passwordHash": hash_password(payload.password),
        "role": payload.role,
        "teamId": user["teamId"],
        "notificationPrefs": NotificationPrefs().model_dump(by_alias=True),
        "createdAt": utc_now(),
    }
    result = await db.users.insert_one(doc)
    created = await db.users.find_one({"_id": result.inserted_id})
    await log_audit(
        db,
        user=user,
        action="create",
        resource="user",
        resource_id=str(result.inserted_id),
        meta={"email": payload.email, "role": payload.role},
    )
    return UserRead.model_validate(serialize_doc(created))


@router.patch("/team/{user_id}", response_model=UserRead)
async def update_team_member(
    user_id: str,
    payload: TeamMemberUpdate,
    actor: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserRead:
    target = await get_doc_or_404(db.users, user_id)
    if target["teamId"] != actor["teamId"]:
        raise HTTPException(status_code=404, detail="User not found")
    if str(target["_id"]) == str(actor["_id"]) and payload.role != actor.get("role"):
        raise HTTPException(status_code=400, detail="Cannot change your own role here")

    await db.users.update_one(
        {"_id": target["_id"]},
        {"$set": {"role": payload.role}},
    )
    await log_audit(
        db,
        user=actor,
        action="update",
        resource="user",
        resource_id=user_id,
        meta={"role": payload.role},
    )
    updated = await get_doc_or_404(db.users, user_id)
    return UserRead.model_validate(serialize_doc(updated))


@router.delete("/team/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_team_member(
    user_id: str,
    actor: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    target = await get_doc_or_404(db.users, user_id)
    if target["teamId"] != actor["teamId"]:
        raise HTTPException(status_code=404, detail="User not found")
    if str(target["_id"]) == str(actor["_id"]):
        raise HTTPException(status_code=400, detail="Cannot remove yourself")
    if target.get("role") == "founder":
        founders = await db.users.count_documents(
            {"teamId": actor["teamId"], "role": "founder"}
        )
        if founders <= 1:
            raise HTTPException(status_code=400, detail="Cannot remove the last founder")

    await db.users.delete_one({"_id": target["_id"]})
    await log_audit(
        db,
        user=actor,
        action="delete",
        resource="user",
        resource_id=user_id,
    )


@router.get("/notifications", response_model=NotificationPrefs)
async def get_notification_prefs(
    current_user: CurrentUser,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> NotificationPrefs:
    prefs = current_user.get("notificationPrefs") or {}
    return NotificationPrefs.model_validate(prefs)


@router.put("/notifications", response_model=NotificationPrefs)
async def update_notification_prefs(
    payload: NotificationPrefs,
    current_user: CurrentUser,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> NotificationPrefs:
    await db.users.update_one(
        {"_id": current_user["_id"]},
        {"$set": {"notificationPrefs": payload.model_dump(by_alias=True)}},
    )
    await log_audit(
        db,
        user=current_user,
        action="update",
        resource="notification_prefs",
        resource_id=str(current_user["_id"]),
    )
    return payload


@router.get("/api-keys", response_model=list[ApiKeyRead])
async def list_api_keys(
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[ApiKeyRead]:
    cursor = db.api_keys.find(
        {"teamId": user["teamId"], "revoked": {"$ne": True}},
        {"keyHash": 0},
    ).sort("createdAt", -1)
    return [ApiKeyRead.model_validate(serialize_doc(d)) async for d in cursor]


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: ApiKeyCreate,
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ApiKeyCreated:
    full, prefix, key_hash = generate_api_key()
    now = utc_now()
    doc = {
        "teamId": user["teamId"],
        "name": payload.name,
        "keyPrefix": prefix,
        "keyHash": key_hash,
        "createdBy": user["_id"],
        "createdAt": now,
        "lastUsedAt": None,
        "revoked": False,
    }
    result = await db.api_keys.insert_one(doc)
    doc["_id"] = result.inserted_id
    await log_audit(
        db,
        user=user,
        action="create",
        resource="api_key",
        resource_id=str(result.inserted_id),
        meta={"name": payload.name, "prefix": prefix},
    )
    return ApiKeyCreated(key=full, apiKey=ApiKeyRead.model_validate(serialize_doc(doc)))


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(
    key_id: str,
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    doc = await get_doc_or_404(db.api_keys, key_id)
    if doc.get("teamId") != user["teamId"]:
        raise HTTPException(status_code=404, detail="API key not found")
    await db.api_keys.update_one(
        {"_id": doc["_id"]},
        {"$set": {"revoked": True, "revokedAt": utc_now()}},
    )
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="api_key",
        resource_id=key_id,
    )


@router.get("/webhooks", response_model=list[WebhookConfigRead])
async def list_webhooks(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[WebhookConfigRead]:
    cursor = db.webhook_configs.find({"teamId": user["teamId"]}).sort("createdAt", -1)
    return [WebhookConfigRead.model_validate(serialize_doc(d)) async for d in cursor]


@router.post("/webhooks", response_model=WebhookConfigRead, status_code=status.HTTP_201_CREATED)
async def create_webhook(
    payload: WebhookConfig,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WebhookConfigRead:
    from app.utils.crud import parse_object_id

    doc = payload.model_dump(by_alias=True, exclude={"id"})
    doc["teamId"] = user["teamId"]
    doc["createdAt"] = utc_now()
    doc["lastTriggeredAt"] = None
    if payload.client_id:
        doc["clientId"] = parse_object_id(payload.client_id, "clientId")
    result = await db.webhook_configs.insert_one(doc)
    doc["_id"] = result.inserted_id
    await log_audit(
        db,
        user=user,
        action="create",
        resource="webhook",
        resource_id=str(result.inserted_id),
        client_id=payload.client_id,
    )
    return WebhookConfigRead.model_validate(serialize_doc(doc))


@router.delete("/webhooks/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(
    webhook_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    doc = await get_doc_or_404(db.webhook_configs, webhook_id)
    if doc.get("teamId") != user["teamId"]:
        raise HTTPException(status_code=404, detail="Webhook not found")
    await db.webhook_configs.delete_one({"_id": doc["_id"]})
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="webhook",
        resource_id=webhook_id,
    )


@router.get("/ai/features", response_model=list[AIFeatureModeEntry])
async def get_ai_feature_map(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[AIFeatureModeEntry]:
    """Full routing map: every AI feature and its assigned cascade mode."""
    rows = await feature_mode_map(db, user["teamId"])
    return [AIFeatureModeEntry.model_validate(r) for r in rows]


@router.get("/ai", response_model=AISettings)
async def get_ai_settings(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AISettings:
    return await get_team_ai_settings(db, user["teamId"])


@router.put("/ai", response_model=AISettings)
async def update_ai_settings(
    payload: AISettingsUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AISettings:
    updated = await update_team_ai_settings(db, user["teamId"], payload)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="ai_settings",
        resource_id=str(user["teamId"]),
        meta=payload.model_dump(by_alias=True, exclude_unset=True),
    )
    return updated


@router.get("/ai/usage", response_model=AIUsageSummary)
async def get_ai_usage(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AIUsageSummary:
    summary = await usage_summary(db, user["teamId"])
    return AIUsageSummary.model_validate(summary)


@router.get("/ai/providers", response_model=list[AIProviderStatus])
async def get_ai_providers(
    _user: dict = Depends(require_role("manager")),
) -> list[AIProviderStatus]:
    rows = provider_status_table()
    return [AIProviderStatus.model_validate(r) for r in rows]


@router.get("/ai/options")
async def get_ai_options_catalog(
    _user: dict = Depends(require_role("manager")),
) -> dict:
    """All AI creation types, providers, endpoints, and env keys needed."""
    from app.services.ai_options import build_ai_options_catalog

    return build_ai_options_catalog().model_dump(by_alias=True)


@router.post("/ai/demo-draft-finalize")
async def demo_draft_finalize(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """
    End-to-end draft+finalize example for Settings UI.
    Uses first active client or generic brand if none.
    """
    client = await db.clients.find_one({"teamId": user["teamId"], "status": "active"})
    client_id = str(client["_id"]) if client else None
    pkg = await prepare_client_ai(db, client_id)
    system = build_client_system(ROLE_EMAIL, pkg)
    brand = pkg.context_used.brand_name or "your client"
    prompt = (
        f"Write a short promotional email (3 sentences) for {brand} "
        f"highlighting their main offering. Warm, conversion-focused tone."
    )
    text, trace = await cascade_generate_text(
        db,
        prompt,
        system=system,
        max_tokens=400,
        feature="email",
        team_id=user["teamId"],
        client_id=client_id,
        user_id=user.get("_id"),
    )
    await log_audit(
        db,
        user=user,
        action="create",
        resource="ai_demo",
        resource_id="draft-finalize",
        client_id=client_id,
    )
    return {
        "output": text,
        "trace": CascadeTrace.model_validate({**trace, "feature": "email"}).model_dump(by_alias=True),
        "contextUsed": pkg.context_used.model_dump(by_alias=True) if pkg.client_id else None,
        "safetyNote": "AI proposes — human approves. Nothing is auto-sent or posted.",
    }


@router.get("/branding", response_model=AgencyBrandingRead)
async def get_agency_branding_settings(
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AgencyBrandingRead:
    from app.services.agency_branding_service import branding_to_read, get_team_agency_branding

    branding = await get_team_agency_branding(db, user["teamId"])
    return branding_to_read(branding)


@router.put("/branding", response_model=AgencyBrandingRead)
async def update_agency_branding_settings(
    payload: AgencyBrandingUpdate,
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AgencyBrandingRead:
    from app.services.agency_branding_service import update_team_agency_branding

    result = await update_team_agency_branding(db, user["teamId"], payload)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="agency_branding",
        resource_id=str(user["teamId"]),
        meta={"fields": list(payload.model_dump(exclude_unset=True).keys())},
    )
    return result


@router.post("/branding/upload")
async def upload_branding_asset(
    file: UploadFile = File(...),
    kind: str = Query(default="logo_light", pattern="^(logo_light|logo_dark|favicon)$"),
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str]:
    from app.services.storage import StorageError, mime_from_filename, upload_bytes

    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File must be under 5MB")
    mime = file.content_type or mime_from_filename(file.filename or "logo.png")
    if not mime.startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image uploads allowed")
    team_folder = f"team-{user['teamId']}"
    try:
        url, _key = await upload_bytes(
            client_id=team_folder,
            filename=file.filename or f"{kind}.png",
            content=content,
            mime_type=mime,
            folder="branding",
        )
    except StorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    await log_audit(
        db,
        user=user,
        action="update",
        resource="agency_branding",
        resource_id=str(user["teamId"]),
        meta={"upload": kind, "url": url},
    )
    return {"url": url, "kind": kind}
