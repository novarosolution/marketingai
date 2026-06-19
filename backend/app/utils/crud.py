import math
from typing import Any, TypeVar

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorCollection
from pydantic import BaseModel

from app.models.common import PaginatedResponse, serialize_doc

T = TypeVar("T", bound=BaseModel)


def parse_object_id(value: str, label: str = "id") -> ObjectId:
    try:
        return ObjectId(value)
    except InvalidId as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}",
        ) from exc


OBJECT_ID_FIELDS = (
    "clientId",
    "teamId",
    "createdBy",
    "userId",
    "ownerId",
    "contactId",
    "subAccountId",
    "clonedFromId",
    "pipelineId",
    "formId",
    "funnelId",
    "segmentId",
)
OBJECT_ID_LIST_FIELDS = ("sourceMetricIds",)


def model_to_doc(model: BaseModel, *, exclude_unset: bool = False) -> dict[str, Any]:
    doc = model.model_dump(by_alias=True, exclude_unset=exclude_unset, mode="json")
    for key in OBJECT_ID_FIELDS:
        if key in doc and isinstance(doc[key], str) and ObjectId.is_valid(doc[key]):
            doc[key] = ObjectId(doc[key])
    for key in OBJECT_ID_LIST_FIELDS:
        if key in doc:
            doc[key] = [
                ObjectId(item) if isinstance(item, str) and ObjectId.is_valid(item) else item
                for item in doc[key]
            ]
    return doc


async def paginate(
    collection: AsyncIOMotorCollection,
    query: dict[str, Any],
    page: int,
    page_size: int,
    sort: list[tuple[str, int]] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    skip = (page - 1) * page_size
    cursor = collection.find(query)
    if sort:
        cursor = cursor.sort(sort)
    total = await collection.count_documents(query)
    docs = await cursor.skip(skip).limit(page_size).to_list(page_size)
    return [serialize_doc(doc) for doc in docs], total


def build_paginated_response(
    items: list[T],
    total: int,
    page: int,
    page_size: int,
    model: type[T],
) -> PaginatedResponse[T]:
    pages = math.ceil(total / page_size) if page_size else 0
    return PaginatedResponse(
        items=[model.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


async def get_doc_or_404(
    collection: AsyncIOMotorCollection, doc_id: str
) -> dict[str, Any]:
    doc = await collection.find_one({"_id": parse_object_id(doc_id)})
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found",
        )
    return serialize_doc(doc)  # type: ignore[return-value]
