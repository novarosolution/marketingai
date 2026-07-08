from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse
from app.models.metric import MetricCreate, MetricRead, MetricUpdate
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("", response_model=PaginatedResponse[MetricRead])
async def list_metrics(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    source: Literal["meta", "google", "ga4", "whatsapp", "manual"] | None = None,
    date_from: date | None = Query(None, alias="dateFrom"),
    date_to: date | None = Query(None, alias="dateTo"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[MetricRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    if source:
        query["source"] = source
    if date_from or date_to:
        date_query: dict = {}
        if date_from:
            date_query["$gte"] = date_from.isoformat()
        if date_to:
            date_query["$lte"] = date_to.isoformat()
        query["date"] = date_query

    docs, total = await paginate(
        db.metrics, query, page, page_size, sort=[("date", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, MetricRead)


@router.post("", response_model=MetricRead, status_code=status.HTTP_201_CREATED)
async def create_metric(
    payload: MetricCreate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MetricRead:
    doc = model_to_doc(payload)
    result = await db.metrics.insert_one(doc)
    created = await get_doc_or_404(db.metrics, str(result.inserted_id))
    return MetricRead.model_validate(created)


@router.get("/{metric_id}", response_model=MetricRead)
async def get_metric(
    metric_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MetricRead:
    doc = await get_doc_or_404(db.metrics, metric_id)
    return MetricRead.model_validate(doc)


@router.patch("/{metric_id}", response_model=MetricRead)
async def update_metric(
    metric_id: str,
    payload: MetricUpdate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MetricRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        doc = await get_doc_or_404(db.metrics, metric_id)
        return MetricRead.model_validate(doc)

    await db.metrics.update_one(
        {"_id": parse_object_id(metric_id)},
        {"$set": updates},
    )
    doc = await get_doc_or_404(db.metrics, metric_id)
    return MetricRead.model_validate(doc)


@router.delete("/{metric_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_metric(
    metric_id: str,
    _user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    result = await db.metrics.delete_one({"_id": parse_object_id(metric_id)})
    if result.deleted_count == 0:
        await get_doc_or_404(db.metrics, metric_id)
