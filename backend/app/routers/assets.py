"""Media assets library."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.asset import AssetRead, AssetUpdate, FolderSummary
from app.models.common import PaginatedResponse, utc_now
from app.services.audit import log_audit
from app.services.storage import StorageError, mime_from_filename, upload_bytes
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/assets", tags=["assets"])


@router.get("", response_model=PaginatedResponse[AssetRead])
async def list_assets(
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    folder: str | None = None,
    type_filter: str | None = Query(None, alias="type"),
    tag: str | None = None,
    q: str | None = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[AssetRead]:
    query: dict = {"clientId": parse_object_id(client_id, "clientId")}
    if folder:
        query["folder"] = folder
    if type_filter in ("image", "video", "doc"):
        query["type"] = type_filter
    if tag:
        query["tags"] = tag
    if q:
        query["$or"] = [
            {"name": {"$regex": q, "$options": "i"}},
            {"tags": {"$regex": q, "$options": "i"}},
            {"folder": {"$regex": q, "$options": "i"}},
        ]
    docs, total = await paginate(
        db.assets, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, AssetRead)


@router.get("/folders", response_model=list[FolderSummary])
async def list_folders(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[FolderSummary]:
    pipeline = [
        {"$match": {"clientId": parse_object_id(client_id, "clientId")}},
        {"$group": {"_id": "$folder", "count": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ]
    rows = await db.assets.aggregate(pipeline).to_list(100)
    return [FolderSummary(folder=r["_id"] or "general", count=r["count"]) for r in rows]


@router.post("/upload", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
async def upload_asset(
    client_id: str = Query(..., alias="clientId"),
    folder: str = Query("general"),
    tags: str = Query(""),
    file: UploadFile = File(...),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AssetRead:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename required")
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 50MB)")

    mime = file.content_type or mime_from_filename(file.filename)
    try:
        url, _key = await upload_bytes(
            client_id=client_id,
            filename=file.filename,
            content=content,
            mime_type=mime,
            folder=folder,
        )
    except StorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    from app.services.storage import _guess_type

    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    doc = {
        "clientId": parse_object_id(client_id),
        "type": _guess_type(mime, file.filename),
        "url": url,
        "name": file.filename,
        "tags": tag_list,
        "folder": folder or "general",
        "mimeType": mime,
        "sizeBytes": len(content),
        "createdAt": utc_now(),
    }
    result = await db.assets.insert_one(doc)
    aid = str(result.inserted_id)
    await log_audit(
        db, user=user, action="upload", resource="assets", resource_id=aid, client_id=client_id
    )
    return AssetRead.model_validate(await get_doc_or_404(db.assets, aid))


@router.get("/{asset_id}", response_model=AssetRead)
async def get_asset(
    asset_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> AssetRead:
    return AssetRead.model_validate(await get_doc_or_404(db.assets, asset_id))


@router.patch("/{asset_id}", response_model=AssetRead)
async def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AssetRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if updates:
        await db.assets.update_one(
            {"_id": parse_object_id(asset_id)}, {"$set": updates}
        )
    await log_audit(
        db, user=user, action="update", resource="assets", resource_id=asset_id
    )
    return AssetRead.model_validate(await get_doc_or_404(db.assets, asset_id))


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    await get_doc_or_404(db.assets, asset_id)
    await db.assets.delete_one({"_id": parse_object_id(asset_id)})
    await log_audit(
        db, user=user, action="delete", resource="assets", resource_id=asset_id
    )
