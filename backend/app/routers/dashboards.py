"""Custom dashboard CRUD — saved widget layouts per client."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.custom_dashboard import (
    CustomDashboardCreate,
    CustomDashboardRead,
    CustomDashboardUpdate,
)
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/dashboards", tags=["dashboards"])


@router.get("", response_model=PaginatedResponse[CustomDashboardRead])
async def list_dashboards(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[CustomDashboardRead]:
    query = {"clientId": parse_object_id(client_id)}
    docs, total = await paginate(
        db.custom_dashboards, query, page, page_size, sort=[("updatedAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, CustomDashboardRead)


@router.post("", response_model=CustomDashboardRead, status_code=status.HTTP_201_CREATED)
async def create_dashboard(
    payload: CustomDashboardCreate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CustomDashboardRead:
    now = utc_now()
    doc = model_to_doc(payload)
    doc["createdAt"] = now
    doc["updatedAt"] = now
    result = await db.custom_dashboards.insert_one(doc)
    created = await get_doc_or_404(db.custom_dashboards, str(result.inserted_id))
    return CustomDashboardRead.model_validate(created)


@router.get("/{dashboard_id}", response_model=CustomDashboardRead)
async def get_dashboard(
    dashboard_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CustomDashboardRead:
    doc = await get_doc_or_404(db.custom_dashboards, dashboard_id)
    return CustomDashboardRead.model_validate(doc)


@router.patch("/{dashboard_id}", response_model=CustomDashboardRead)
async def update_dashboard(
    dashboard_id: str,
    payload: CustomDashboardUpdate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CustomDashboardRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if updates:
        updates["updatedAt"] = utc_now()
        await db.custom_dashboards.update_one(
            {"_id": parse_object_id(dashboard_id)},
            {"$set": updates},
        )
    doc = await get_doc_or_404(db.custom_dashboards, dashboard_id)
    return CustomDashboardRead.model_validate(doc)


@router.delete("/{dashboard_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dashboard(
    dashboard_id: str,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    result = await db.custom_dashboards.delete_one({"_id": parse_object_id(dashboard_id)})
    if result.deleted_count == 0:
        await get_doc_or_404(db.custom_dashboards, dashboard_id)
