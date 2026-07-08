"""OAuth connect/callback routes, integrations hub, and metrics sync."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.analytics import IntegrationStatusItem, SyncResponse
from app.models.settings import IntegrationHubItem
from app.services.audit import log_audit
from app.services.integrations import ga4, google_ads, meta_ads
from app.services.integrations_hub import build_integrations_hub
from app.services.sync import sync_all
from app.utils.crud import get_doc_or_404, parse_object_id, serialize_doc

router = APIRouter(prefix="/integrations", tags=["integrations"])

Provider = Literal["meta", "google_ads", "ga4", "google_business"]

CONNECT_HANDLERS = {
    "meta": meta_ads.begin_connect,
    "google_ads": google_ads.begin_connect,
    "ga4": ga4.begin_connect,
}

CALLBACK_HANDLERS = {
    "meta": meta_ads.handle_callback,
    "google_ads": google_ads.handle_callback,
    "ga4": ga4.handle_callback,
}


@router.get("/hub", response_model=list[IntegrationHubItem])
async def integrations_hub(
    client_id: str | None = Query(None, alias="clientId"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[IntegrationHubItem]:
    """Unified integrations hub with status and last sync for all providers."""
    return await build_integrations_hub(
        db, client_id=client_id, team_id=user["teamId"]
    )


@router.post("/sync", response_model=SyncResponse)
async def trigger_sync(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SyncResponse:
    """Manually trigger a metrics sync for all connected integrations."""
    result = await sync_all(db)
    return SyncResponse.model_validate(result)


@router.get("", response_model=list[IntegrationStatusItem])
async def list_integrations(
    client_id: str | None = Query(None, alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[IntegrationStatusItem]:
    """List integration connections (tokens are never returned)."""
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")

    cursor = db.integrations.find(query, {"accessToken": 0, "refreshToken": 0})
    items = []
    async for doc in cursor:
        serialized = serialize_doc(doc)
        items.append(IntegrationStatusItem.model_validate(serialized))
    return items


@router.delete("/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_integration(
    integration_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    """Disconnect an OAuth integration and remove stored tokens."""
    doc = await get_doc_or_404(db.integrations, integration_id)
    await db.integrations.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "status": "disconnected",
                "accessToken": "",
                "refreshToken": "",
            }
        },
    )
    await log_audit(
        db,
        user=user,
        action="disconnect",
        resource="integration",
        resource_id=integration_id,
        client_id=str(doc.get("clientId", "")),
        meta={"provider": doc.get("provider")},
    )


@router.get("/google_business/connect")
async def connect_google_business(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(require_role("manager")),
) -> RedirectResponse:
    from app.services.google_oauth import begin_gbp_connect

    url = await begin_gbp_connect(db, client_id)
    return RedirectResponse(url)


@router.get("/google_business/callback")
async def google_business_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RedirectResponse:
    from app.services.google_oauth import handle_gbp_callback

    result = await handle_gbp_callback(db, code=code, state=state)
    client_id = result.get("clientId", "")
    redirect = (
        f"{settings.frontend_origin}/settings"
        f"?tab=integrations&clientId={client_id}&connected=google_business"
    )
    return RedirectResponse(redirect)


@router.get("/{provider}/connect")
async def connect_provider(
    provider: Provider,
    client_id: str = Query(..., alias="clientId"),
    account_id: str = Query("", alias="accountId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(require_role("manager")),
) -> RedirectResponse:
    """Start OAuth flow — redirects to Meta or Google consent screen."""
    handler = CONNECT_HANDLERS.get(provider)
    if handler is None:
        raise HTTPException(status_code=404, detail="Unknown provider")
    url = await handler(db, client_id, account_id=account_id)
    return RedirectResponse(url)


@router.get("/{provider}/callback")
async def oauth_callback(
    provider: Provider,
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RedirectResponse:
    """OAuth callback — exchanges code for tokens and stores them encrypted."""
    handler = CALLBACK_HANDLERS.get(provider)
    if handler is None:
        raise HTTPException(status_code=404, detail="Unknown provider")
    result = await handler(db, code=code, state=state)
    client_id = result.get("clientId", "")
    redirect = (
        f"{settings.frontend_origin}/settings"
        f"?tab=integrations&clientId={client_id}&connected={provider}"
    )
    return RedirectResponse(redirect)
