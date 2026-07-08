from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse, Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.client import ClientCreate, ClientRead, ClientUpdate
from app.models.common import PaginatedResponse, utc_now
from app.models.portal import ClientUserRead, PortalUserInvite
from app.models.sub_account import CloneSetupRequest, CloneSetupResponse, FounderDashboardResponse
from app.services.audit import log_audit
from app.services.auth import hash_password
from app.services.client_access import assert_client_in_team, sub_account_ids_for_team
from app.services.brand_profile_merge import merge_brand_profile
from app.services.client_clone import create_client_from_template
from app.services.client_dpdp import erase_client_data, export_client_data, export_client_json
from app.services.founder_dashboard import get_founder_dashboard
from app.services.sub_account_usage import check_client_limit
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
    serialize_doc,
)

router = APIRouter(prefix="/clients", tags=["clients"])


async def _client_query_for_user(db: AsyncIOMotorDatabase, user: dict) -> dict:
    sub_ids = await sub_account_ids_for_team(db, user["teamId"])
    return {"subAccountId": {"$in": sub_ids}}


def _portal_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]
    return slug or "client"


@router.get("", response_model=PaginatedResponse[ClientRead])
async def list_clients(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    status_filter: Literal["active", "onboarding", "paused"] | None = Query(
        None, alias="status"
    ),
    type_filter: Literal["service", "product"] | None = Query(None, alias="type"),
    sub_account_id: str | None = Query(None, alias="subAccountId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> PaginatedResponse[ClientRead]:
    query = await _client_query_for_user(db, user)
    if status_filter:
        query["status"] = status_filter
    if type_filter:
        query["type"] = type_filter
    if sub_account_id:
        query["subAccountId"] = parse_object_id(sub_account_id)

    docs, total = await paginate(
        db.clients, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, ClientRead)


@router.get("/founder-dashboard", response_model=FounderDashboardResponse)
async def founder_dashboard(
    range_key: str = Query("30d", alias="range"),
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FounderDashboardResponse:
    data = await get_founder_dashboard(db, user["teamId"], range_key=range_key)
    return FounderDashboardResponse.model_validate(data)


@router.post("", response_model=ClientRead, status_code=status.HTTP_201_CREATED)
async def create_client(
    payload: ClientCreate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ClientRead:
    sub = await get_doc_or_404(db.sub_accounts, payload.sub_account_id)
    if str(sub.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=403, detail="Invalid sub-account")
    await check_client_limit(db, payload.sub_account_id)
    from app.services.billing import check_usage_limits

    await check_usage_limits(db, user["teamId"], resource="clients")

    doc = model_to_doc(payload)
    doc["teamId"] = user["teamId"]
    doc["status"] = "onboarding"
    doc["createdAt"] = utc_now()
    result = await db.clients.insert_one(doc)
    created = await get_doc_or_404(db.clients, str(result.inserted_id))
    await log_audit(
        db,
        user=user,
        action="create",
        resource="clients",
        resource_id=str(result.inserted_id),
        client_id=str(result.inserted_id),
    )
    return ClientRead.model_validate(created)


@router.get("/{client_id}/portal-users", response_model=list[ClientUserRead])
async def list_portal_users(
    client_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[ClientUserRead]:
    await assert_client_in_team(db, user, client_id)
    docs = await db.client_users.find(
        {"clientId": parse_object_id(client_id)}
    ).sort("createdAt", -1).to_list(50)
    return [ClientUserRead.model_validate(serialize_doc(d)) for d in docs]


@router.post(
    "/{client_id}/portal-users",
    response_model=ClientUserRead,
    status_code=status.HTTP_201_CREATED,
)
async def invite_portal_user(
    client_id: str,
    payload: PortalUserInvite,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ClientUserRead:
    client = await assert_client_in_team(db, user, client_id)
    existing = await db.client_users.find_one({"email": payload.email.lower()})
    if existing:
        raise HTTPException(status_code=400, detail="Portal email already registered")

    client_oid = parse_object_id(client_id)
    now = utc_now()
    slug = _portal_slug(client.get("name", "client"))
    portal = dict(client.get("portalSettings") or {})
    portal.setdefault("enabled", True)
    portal.setdefault("slug", slug)
    portal.setdefault(
        "branding",
        {"brandName": client.get("name", ""), "accentColor": "#2a6bff", "logoUrl": ""},
    )
    portal.setdefault(
        "features",
        {
            "dashboards": True,
            "reports": True,
            "approvals": True,
            "invoices": True,
            "messaging": True,
        },
    )
    await db.clients.update_one(
        {"_id": client_oid},
        {"$set": {"portalSettings": portal, "status": "active"}},
    )

    doc = {
        "name": payload.name,
        "email": payload.email.lower(),
        "passwordHash": hash_password(payload.password),
        "clientId": client_oid,
        "status": "active",
        "createdAt": now,
    }
    result = await db.client_users.insert_one(doc)
    created = await db.client_users.find_one({"_id": result.inserted_id})
    await log_audit(
        db,
        user=user,
        action="create",
        resource="client_users",
        resource_id=str(result.inserted_id),
        client_id=client_id,
        meta={"email": payload.email},
    )
    return ClientUserRead.model_validate(serialize_doc(created))


@router.get("/{client_id}", response_model=ClientRead)
async def get_client(
    client_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ClientRead:
    doc = await assert_client_in_team(db, user, client_id)
    return ClientRead.model_validate(doc)


@router.patch("/{client_id}", response_model=ClientRead)
async def update_client(
    client_id: str,
    payload: ClientUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ClientRead:
    existing = await assert_client_in_team(db, user, client_id)

    updates = model_to_doc(payload, exclude_unset=True)
    updates.pop("brandProfile", None)
    if payload.portal_settings is not None:
        current = dict(existing.get("portalSettings") or {})
        incoming = model_to_doc(payload.portal_settings, exclude_unset=True)
        if "branding" in incoming and isinstance(incoming["branding"], dict):
            incoming["branding"] = {**(current.get("branding") or {}), **incoming["branding"]}
        if "features" in incoming and isinstance(incoming["features"], dict):
            incoming["features"] = {**(current.get("features") or {}), **incoming["features"]}
        updates["portalSettings"] = {**current, **incoming}
    if payload.brand_profile is not None:
        current_profile = dict(existing.get("brandProfile") or {})
        incoming_profile = model_to_doc(payload.brand_profile, exclude_unset=True)
        updates["brandProfile"] = merge_brand_profile(current_profile, incoming_profile)
    if not updates:
        return ClientRead.model_validate(existing)

    await db.clients.update_one(
        {"_id": parse_object_id(client_id)},
        {"$set": updates},
    )
    doc = await get_doc_or_404(db.clients, client_id)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="clients",
        resource_id=client_id,
        client_id=client_id,
        meta={"fields": list(updates.keys())},
    )
    return ClientRead.model_validate(doc)


@router.post("/{client_id}/clone-setup", response_model=CloneSetupResponse)
async def clone_setup_to_new_client(
    client_id: str,
    payload: CloneSetupRequest,
    sub_account_id: str = Query(..., alias="subAccountId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CloneSetupResponse:
    await assert_client_in_team(db, user, client_id)
    template = await get_doc_or_404(db.clients, client_id)

    new_id, counts = await create_client_from_template(
        db,
        sub_account_id=sub_account_id,
        template_client_id=client_id,
        team_id=user["teamId"],
        name=payload.name,
        industry=payload.industry,
        client_type=payload.type,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        include_workflows=payload.include_workflows,
        include_funnels=payload.include_funnels,
        include_content=payload.include_content,
    )
    await log_audit(
        db,
        user=user,
        action="create",
        resource="clients",
        resource_id=new_id,
        client_id=new_id,
        meta={"clonedFrom": client_id, "counts": counts},
    )
    return CloneSetupResponse(clientId=new_id, cloned=counts)


@router.get("/{client_id}/export")
async def export_client_dpdp(
    client_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    await assert_client_in_team(db, user, client_id)
    payload = await export_client_data(db, client_id)
    await log_audit(
        db,
        user=user,
        action="export",
        resource="clients",
        resource_id=client_id,
        client_id=client_id,
        meta={"dpdp": True},
    )
    return Response(
        content=export_client_json(payload),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="client-{client_id}-export.json"'
        },
    )


@router.post("/{client_id}/erase")
async def erase_client_dpdp(
    client_id: str,
    reason: str = Query("DPDP erasure request"),
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> JSONResponse:
    await assert_client_in_team(db, user, client_id)
    result = await erase_client_data(
        db,
        client_id,
        reason=reason,
        user_id=user["_id"],
    )
    return JSONResponse(result)


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client(
    client_id: str,
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    """Founder-only — cascades DPDP erasure across all client-scoped data."""
    await assert_client_in_team(db, user, client_id)
    await erase_client_data(db, client_id, reason="Client deleted", user_id=user["_id"])
