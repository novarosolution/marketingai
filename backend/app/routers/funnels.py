"""Marketing funnels API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.funnel import FunnelCreate, FunnelRead, FunnelStats, FunnelUpdate
from app.services.audit import log_audit
from app.services.client_access import assert_client_in_team
from app.services.funnel_tracking import compute_funnel_stats
from app.services.funnel_validation import (
    validate_funnel_name,
    validate_funnel_steps,
    validate_step_refs,
)
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/funnels", tags=["funnels"])


def _funnel_query(*, client_id: str, q: str | None) -> dict:
    query: dict = {"clientId": parse_object_id(client_id, "clientId")}
    if q:
        query["name"] = {"$regex": q, "$options": "i"}
    return query


async def _assert_funnel_access(
    db: AsyncIOMotorDatabase, user: dict, funnel: dict
) -> None:
    await assert_client_in_team(db, user, str(funnel["clientId"]))


@router.get("", response_model=PaginatedResponse[FunnelRead])
async def list_funnels(
    client_id: str = Query(..., alias="clientId"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    q: str | None = Query(None, description="Search funnel name"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> PaginatedResponse[FunnelRead]:
    await assert_client_in_team(db, user, client_id)
    query = _funnel_query(client_id=client_id, q=q)
    docs, total = await paginate(
        db.funnels, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, FunnelRead)


@router.post("", response_model=FunnelRead, status_code=status.HTTP_201_CREATED)
async def create_funnel(
    payload: FunnelCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FunnelRead:
    from app.services.billing import check_client_resource_limits, check_usage_limits
    from app.services.sub_account_usage import check_sub_account_limit, sub_account_id_for_client

    await assert_client_in_team(db, user, payload.client_id)
    validate_funnel_name(payload.name)
    steps = [s.model_dump(by_alias=True) for s in payload.steps]
    validate_funnel_steps(steps)
    await validate_step_refs(db, client_id=payload.client_id, steps=steps)

    await check_usage_limits(db, user["teamId"], resource="funnels")
    await check_client_resource_limits(db, user["teamId"], payload.client_id, resource="funnels")
    sub_id = await sub_account_id_for_client(db, payload.client_id)
    if sub_id:
        await check_sub_account_limit(db, sub_id, "funnels")
    doc = model_to_doc(payload)
    doc["createdAt"] = utc_now()
    result = await db.funnels.insert_one(doc)
    fid = str(result.inserted_id)
    await log_audit(
        db,
        user=user,
        action="create",
        resource="funnels",
        resource_id=fid,
        client_id=payload.client_id,
    )
    created = await get_doc_or_404(db.funnels, fid)
    return FunnelRead.model_validate(created)


@router.get("/{funnel_id}", response_model=FunnelRead)
async def get_funnel(
    funnel_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FunnelRead:
    doc = await get_doc_or_404(db.funnels, funnel_id)
    await _assert_funnel_access(db, user, doc)
    return FunnelRead.model_validate(doc)


@router.get("/{funnel_id}/stats", response_model=FunnelStats)
async def funnel_stats(
    funnel_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FunnelStats:
    doc = await get_doc_or_404(db.funnels, funnel_id)
    await _assert_funnel_access(db, user, doc)
    return await compute_funnel_stats(db, doc)


@router.patch("/{funnel_id}", response_model=FunnelRead)
async def update_funnel(
    funnel_id: str,
    payload: FunnelUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FunnelRead:
    existing = await get_doc_or_404(db.funnels, funnel_id)
    await _assert_funnel_access(db, user, existing)

    validate_funnel_name(payload.name)
    if payload.steps is not None:
        steps = [s.model_dump(by_alias=True) for s in payload.steps]
        validate_funnel_steps(steps)
        await validate_step_refs(
            db, client_id=str(existing["clientId"]), steps=steps
        )

    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        return FunnelRead.model_validate(existing)
    await db.funnels.update_one(
        {"_id": parse_object_id(funnel_id)}, {"$set": updates}
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="funnels",
        resource_id=funnel_id,
        client_id=str(existing.get("clientId", "")),
        meta={"fields": list(updates.keys())},
    )
    doc = await get_doc_or_404(db.funnels, funnel_id)
    return FunnelRead.model_validate(doc)


@router.delete("/{funnel_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_funnel(
    funnel_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.funnels, funnel_id)
    await _assert_funnel_access(db, user, existing)
    await db.funnel_events.delete_many({"funnelId": parse_object_id(funnel_id)})
    result = await db.funnels.delete_one({"_id": parse_object_id(funnel_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Funnel not found")
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="funnels",
        resource_id=funnel_id,
        client_id=str(existing.get("clientId", "")),
    )
