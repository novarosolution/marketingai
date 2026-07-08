"""Long-term memory API — view, search, edit, pin, delete."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.memory import MemoryCreate, MemoryListResponse, MemoryRead, MemoryUpdate
from app.services.audit import log_audit
from app.services.client_access import assert_client_in_team
from app.services.memory.decay import apply_memory_decay, resolve_conflict
from app.services.memory.search import list_conflicts, list_memories
from app.services.memory.store import (
    create_memory,
    delete_memory,
    get_memory,
    reset_client_memories,
    serialize_memory,
    update_memory,
)

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("", response_model=MemoryListResponse)
async def list_memory_entries(
    scope: str | None = Query(default=None),
    client_id: str | None = Query(default=None, alias="clientId"),
    search: str = Query(default=""),
    status: str = Query(default="active"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MemoryListResponse:
    if client_id:
        await assert_client_in_team(db, _user, client_id)
    await apply_memory_decay(db, team_id=_user["teamId"])
    items, total = await list_memories(
        db,
        team_id=_user["teamId"],
        user_id=_user["_id"],
        scope=scope,
        client_id=client_id,
        search=search,
        status=status,
        page=page,
        page_size=page_size,
    )
    conflicts = await list_conflicts(db, team_id=_user["teamId"]) if _user.get("role") in ("manager", "founder") else []
    return MemoryListResponse(
        items=[MemoryRead.model_validate(i) for i in items],
        total=total,
        page=page,
        pageSize=page_size,
        conflicts=conflicts,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_memory_entry(
    payload: MemoryCreate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    if payload.scope == "client":
        if not payload.client_id:
            raise HTTPException(status_code=400, detail="clientId required for client scope")
        await assert_client_in_team(db, _user, payload.client_id)
    if payload.scope == "agency" and _user.get("role") not in ("manager", "founder"):
        raise HTTPException(status_code=403, detail="Only managers can create agency-level memories")

    mid = await create_memory(
        db,
        team_id=_user["teamId"],
        user_id=_user["_id"],
        content=payload.content,
        scope=payload.scope,
        source=payload.source,
        client_id=payload.client_id,
        importance=payload.importance,
        confidence=1.0,
        pinned=payload.pinned,
        skip_dedupe=False,
    )
    if not mid:
        raise HTTPException(status_code=409, detail="Duplicate memory already exists")
    await log_audit(
        db,
        user=_user,
        action="create",
        resource="ai_memory",
        resource_id=mid,
        client_id=payload.client_id,
        meta={"scope": payload.scope, "source": payload.source},
    )
    doc = await get_memory(db, team_id=_user["teamId"], memory_id=mid)
    return serialize_memory(doc or {})


@router.patch("/{memory_id}")
async def patch_memory_entry(
    memory_id: str,
    payload: MemoryUpdate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    existing = await get_memory(db, team_id=_user["teamId"], memory_id=memory_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Memory not found")
    if existing.get("scope") == "user" and str(existing.get("userId")) != str(_user["_id"]):
        if _user.get("role") not in ("manager", "founder"):
            raise HTTPException(status_code=403, detail="Cannot edit another user's memory")
    doc = await update_memory(
        db,
        team_id=_user["teamId"],
        memory_id=memory_id,
        content=payload.content,
        importance=payload.importance,
        pinned=payload.pinned,
        status=payload.status,
    )
    await log_audit(
        db,
        user=_user,
        action="update",
        resource="ai_memory",
        resource_id=memory_id,
        client_id=str(existing.get("clientId")) if existing.get("clientId") else None,
    )
    return serialize_memory(doc or {})


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_memory_entry(
    memory_id: str,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_memory(db, team_id=_user["teamId"], memory_id=memory_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Memory not found")
    ok = await delete_memory(db, team_id=_user["teamId"], memory_id=memory_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Memory not found")
    await log_audit(
        db,
        user=_user,
        action="delete",
        resource="ai_memory",
        resource_id=memory_id,
        client_id=str(existing.get("clientId")) if existing.get("clientId") else None,
    )


@router.post("/reset-client")
async def reset_client_memory(
    client_id: str = Query(alias="clientId"),
    _user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    await assert_client_in_team(db, _user, client_id)
    count = await reset_client_memories(db, team_id=_user["teamId"], client_id=client_id)
    await log_audit(
        db,
        user=_user,
        action="delete",
        resource="ai_memory_reset",
        resource_id=client_id,
        client_id=client_id,
        meta={"count": count},
    )
    return {"clientId": client_id, "deleted": count}


@router.post("/conflicts/resolve")
async def resolve_memory_conflict(
    keep_id: str = Query(alias="keepId"),
    discard_id: str = Query(alias="discardId"),
    _user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    await resolve_conflict(db, team_id=_user["teamId"], keep_id=keep_id, discard_id=discard_id)
    await log_audit(
        db,
        user=_user,
        action="update",
        resource="ai_memory_conflict",
        resource_id=keep_id,
        meta={"discardId": discard_id},
    )
    return {"status": "resolved", "keepId": keep_id, "discardId": discard_id}
