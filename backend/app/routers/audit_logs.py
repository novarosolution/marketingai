"""Audit log viewer — who, what, when, clientId."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.audit_log import AuditLogEnriched
from app.models.common import PaginatedResponse
from app.utils.crud import build_paginated_response, paginate, parse_object_id

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


@router.get("", response_model=PaginatedResponse[AuditLogEnriched])
async def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    resource: str | None = None,
    action: str | None = None,
    _user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PaginatedResponse[AuditLogEnriched]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    if resource:
        query["resource"] = resource
    if action:
        query["action"] = action

    docs, total = await paginate(
        db.audit_logs, query, page, page_size, sort=[("at", -1)]
    )

    user_ids = {d["userId"] for d in docs if d.get("userId")}
    users = {}
    if user_ids:
        async for u in db.users.find({"_id": {"$in": list(user_ids)}}):
            users[u["_id"]] = u.get("name", u.get("email", ""))

    enriched = []
    for doc in docs:
        item = dict(doc)
        item["userName"] = users.get(doc.get("userId"), "System")
        enriched.append(AuditLogEnriched.model_validate(item))

    return build_paginated_response(enriched, total, page, page_size, AuditLogEnriched)
