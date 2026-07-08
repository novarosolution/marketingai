"""Sub-account CRUD, agency overview, and client templating."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.sub_account import (
    AgencyOverviewResponse,
    CloneSetupRequest,
    CloneSetupResponse,
    SubAccountCreate,
    SubAccountRead,
    SubAccountUpdate,
)
from app.services.agency_overview import get_agency_overview
from app.services.client_clone import create_client_from_template
from app.services.sub_account_usage import compute_usage
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
    serialize_doc,
)

router = APIRouter(prefix="/sub-accounts", tags=["sub-accounts"])


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]


def _team_filter(user: dict) -> dict:
    return {"teamId": user["teamId"]}


@router.get("", response_model=PaginatedResponse[SubAccountRead])
async def list_sub_accounts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PaginatedResponse[SubAccountRead]:
    query = _team_filter(user)
    docs, total = await paginate(
        db.sub_accounts, query, page, page_size, sort=[("createdAt", -1)]
    )
    items: list[SubAccountRead] = []
    for doc in docs:
        usage = await compute_usage(db, str(doc["_id"]))
        items.append(
            SubAccountRead.model_validate({**doc, "usage": usage})
        )
    pages = (total + page_size - 1) // page_size if page_size else 0
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.post("", response_model=SubAccountRead, status_code=status.HTTP_201_CREATED)
async def create_sub_account(
    payload: SubAccountCreate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SubAccountRead:
    doc = model_to_doc(payload)
    doc["teamId"] = user["teamId"]
    if not doc.get("slug"):
        doc["slug"] = _slugify(payload.name)
    doc["createdAt"] = utc_now()
    result = await db.sub_accounts.insert_one(doc)
    created = serialize_doc(await get_doc_or_404(db.sub_accounts, str(result.inserted_id)))
    usage = await compute_usage(db, str(result.inserted_id))
    return SubAccountRead.model_validate({**created, "usage": usage})


@router.get("/{sub_account_id}", response_model=SubAccountRead)
async def get_sub_account(
    sub_account_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SubAccountRead:
    doc = await get_doc_or_404(db.sub_accounts, sub_account_id)
    if str(doc.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=404, detail="Sub-account not found")
    usage = await compute_usage(db, sub_account_id)
    return SubAccountRead.model_validate({**serialize_doc(doc), "usage": usage})


@router.patch("/{sub_account_id}", response_model=SubAccountRead)
async def update_sub_account(
    sub_account_id: str,
    payload: SubAccountUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SubAccountRead:
    existing = await get_doc_or_404(db.sub_accounts, sub_account_id)
    if str(existing.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=404, detail="Sub-account not found")

    updates = model_to_doc(payload, exclude_unset=True)
    if payload.branding is not None:
        current = dict(existing.get("branding") or {})
        incoming = model_to_doc(payload.branding, exclude_unset=True)
        updates["branding"] = {**current, **incoming}
    if payload.usage_limits is not None:
        current = dict(existing.get("usageLimits") or {})
        incoming = model_to_doc(payload.usage_limits, exclude_unset=True)
        updates["usageLimits"] = {**current, **incoming}

    if updates:
        await db.sub_accounts.update_one(
            {"_id": parse_object_id(sub_account_id)},
            {"$set": updates},
        )
    doc = await get_doc_or_404(db.sub_accounts, sub_account_id)
    usage = await compute_usage(db, sub_account_id)
    return SubAccountRead.model_validate({**serialize_doc(doc), "usage": usage})


@router.get("/{sub_account_id}/overview", response_model=AgencyOverviewResponse)
async def sub_account_overview(
    sub_account_id: str,
    range_key: str = Query("30d", alias="range"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AgencyOverviewResponse:
    doc = await get_doc_or_404(db.sub_accounts, sub_account_id)
    if str(doc.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=404, detail="Sub-account not found")
    data = await get_agency_overview(db, sub_account_id, range_key=range_key)
    return AgencyOverviewResponse.model_validate(data)


@router.post(
    "/{sub_account_id}/clients/from-template",
    response_model=CloneSetupResponse,
    status_code=status.HTTP_201_CREATED,
)
async def clone_client_from_template(
    sub_account_id: str,
    payload: CloneSetupRequest,
    template_client_id: str = Query(..., alias="templateClientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CloneSetupResponse:
    doc = await get_doc_or_404(db.sub_accounts, sub_account_id)
    if str(doc.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=404, detail="Sub-account not found")

    new_id, counts = await create_client_from_template(
        db,
        sub_account_id=sub_account_id,
        template_client_id=template_client_id,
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
    return CloneSetupResponse(clientId=new_id, cloned=counts)
