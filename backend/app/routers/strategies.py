from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse
from app.models.strategy import StrategyCreate, StrategyRead, StrategyUpdate
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/strategies", tags=["strategies"])


@router.get("", response_model=PaginatedResponse[StrategyRead])
async def list_strategies(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    status_filter: Literal["active", "archived"] | None = Query(None, alias="status"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[StrategyRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    if status_filter:
        query["status"] = status_filter

    docs, total = await paginate(
        db.strategies, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, StrategyRead)


@router.post("", response_model=StrategyRead, status_code=status.HTTP_201_CREATED)
async def create_strategy(
    payload: StrategyCreate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StrategyRead:
    from app.models.common import utc_now

    doc = model_to_doc(payload)
    doc["createdAt"] = utc_now()
    result = await db.strategies.insert_one(doc)
    created = await get_doc_or_404(db.strategies, str(result.inserted_id))
    return StrategyRead.model_validate(created)


@router.get("/{strategy_id}", response_model=StrategyRead)
async def get_strategy(
    strategy_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StrategyRead:
    doc = await get_doc_or_404(db.strategies, strategy_id)
    return StrategyRead.model_validate(doc)


@router.patch("/{strategy_id}", response_model=StrategyRead)
async def update_strategy(
    strategy_id: str,
    payload: StrategyUpdate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StrategyRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        doc = await get_doc_or_404(db.strategies, strategy_id)
        return StrategyRead.model_validate(doc)

    await db.strategies.update_one(
        {"_id": parse_object_id(strategy_id)},
        {"$set": updates},
    )
    doc = await get_doc_or_404(db.strategies, strategy_id)
    return StrategyRead.model_validate(doc)


@router.delete("/{strategy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_strategy(
    strategy_id: str,
    _user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    result = await db.strategies.delete_one({"_id": parse_object_id(strategy_id)})
    if result.deleted_count == 0:
        await get_doc_or_404(db.strategies, strategy_id)
