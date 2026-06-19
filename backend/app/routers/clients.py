from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.client import ClientCreate, ClientRead, ClientUpdate
from app.models.common import PaginatedResponse, utc_now
from app.models.sub_account import CloneSetupRequest, CloneSetupResponse
from app.services.client_clone import create_client_from_template
from app.services.sub_account_usage import check_client_limit
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/clients", tags=["clients"])


async def _client_query_for_user(db: AsyncIOMotorDatabase, user: dict) -> dict:
    sub_ids = await db.sub_accounts.distinct("_id", {"teamId": user["teamId"]})
    return {"subAccountId": {"$in": sub_ids}}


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
    doc["createdAt"] = utc_now()
    result = await db.clients.insert_one(doc)
    created = await get_doc_or_404(db.clients, str(result.inserted_id))
    return ClientRead.model_validate(created)


@router.get("/{client_id}", response_model=ClientRead)
async def get_client(
    client_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ClientRead:
    doc = await get_doc_or_404(db.clients, client_id)
    query = await _client_query_for_user(db, user)
    if doc.get("subAccountId") not in query.get("subAccountId", {}).get("$in", []):
        raise HTTPException(status_code=404, detail="Client not found")
    return ClientRead.model_validate(doc)


@router.patch("/{client_id}", response_model=ClientRead)
async def update_client(
    client_id: str,
    payload: ClientUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ClientRead:
    existing = await get_doc_or_404(db.clients, client_id)
    query = await _client_query_for_user(db, user)
    if existing.get("subAccountId") not in query.get("subAccountId", {}).get("$in", []):
        raise HTTPException(status_code=404, detail="Client not found")

    updates = model_to_doc(payload, exclude_unset=True)
    if payload.portal_settings is not None:
        current = dict(existing.get("portalSettings") or {})
        incoming = model_to_doc(payload.portal_settings, exclude_unset=True)
        if "branding" in incoming and isinstance(incoming["branding"], dict):
            incoming["branding"] = {**(current.get("branding") or {}), **incoming["branding"]}
        if "features" in incoming and isinstance(incoming["features"], dict):
            incoming["features"] = {**(current.get("features") or {}), **incoming["features"]}
        updates["portalSettings"] = {**current, **incoming}
    if not updates:
        return ClientRead.model_validate(existing)

    await db.clients.update_one(
        {"_id": parse_object_id(client_id)},
        {"$set": updates},
    )
    doc = await get_doc_or_404(db.clients, client_id)
    return ClientRead.model_validate(doc)


@router.post("/{client_id}/clone-setup", response_model=CloneSetupResponse)
async def clone_setup_to_new_client(
    client_id: str,
    payload: CloneSetupRequest,
    sub_account_id: str = Query(..., alias="subAccountId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CloneSetupResponse:
    template = await get_doc_or_404(db.clients, client_id)
    query = await _client_query_for_user(db, user)
    if template.get("subAccountId") not in query.get("subAccountId", {}).get("$in", []):
        raise HTTPException(status_code=404, detail="Template client not found")

    new_id, counts = await create_client_from_template(
        db,
        sub_account_id=sub_account_id,
        template_client_id=client_id,
        name=payload.name,
        industry=payload.industry,
        client_type=payload.type,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        include_workflows=payload.include_workflows,
        include_funnels=payload.include_funnels,
        include_content=payload.include_content,
    )
    return CloneSetupResponse(clientId=new_id, cloned=counts)


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client(
    client_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.clients, client_id)
    query = await _client_query_for_user(db, user)
    if existing.get("subAccountId") not in query.get("subAccountId", {}).get("$in", []):
        raise HTTPException(status_code=404, detail="Client not found")
    result = await db.clients.delete_one({"_id": parse_object_id(client_id)})
    if result.deleted_count == 0:
        await get_doc_or_404(db.clients, client_id)
