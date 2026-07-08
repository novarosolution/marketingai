"""Task CRUD for team kanban board."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.task import TaskCreate, TaskRead, TaskUpdate
from app.services.audit import log_audit
from app.services.notification_service import notify_user
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


async def _assignee_name(db: AsyncIOMotorDatabase, assignee_id: str) -> str:
    if not assignee_id:
        return ""
    user = await db.users.find_one({"_id": parse_object_id(assignee_id)})
    return user.get("name", "") if user else ""


@router.get("", response_model=PaginatedResponse[TaskRead])
async def list_tasks(
    client_id: str = Query(..., alias="clientId"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200, alias="pageSize"),
    status_filter: str | None = Query(None, alias="status"),
    assignee_id: str | None = Query(None, alias="assigneeId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[TaskRead]:
    query: dict = {"clientId": parse_object_id(client_id)}
    if status_filter:
        query["status"] = status_filter
    if assignee_id:
        query["assigneeId"] = assignee_id
    docs, total = await paginate(
        db.tasks, query, page, page_size, sort=[("due", 1), ("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, TaskRead)


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TaskRead:
    doc = model_to_doc(payload)
    doc["assigneeName"] = await _assignee_name(db, payload.assignee_id)
    doc["createdBy"] = str(user["_id"])
    doc["createdAt"] = utc_now()
    doc["updatedAt"] = utc_now()
    if payload.related_to:
        doc["relatedTo"] = model_to_doc(payload.related_to)
    result = await db.tasks.insert_one(doc)
    tid = str(result.inserted_id)

    if payload.assignee_id and payload.assignee_id != str(user["_id"]):
        link = f"{settings.frontend_origin.rstrip('/')}/tasks"
        await notify_user(
            db,
            user_id=payload.assignee_id,
            ntype="task_assigned",
            title=f"Task assigned: {payload.title}",
            body=f"{user.get('name', 'Someone')} assigned you a task",
            link=link,
            client_id=payload.client_id,
        )

    await log_audit(
        db, user=user, action="create", resource="tasks",
        resource_id=tid, client_id=payload.client_id,
    )
    return TaskRead.model_validate(await get_doc_or_404(db.tasks, tid))


@router.patch("/{task_id}", response_model=TaskRead)
async def update_task(
    task_id: str,
    payload: TaskUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TaskRead:
    existing = await get_doc_or_404(db.tasks, task_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if "assigneeId" in updates:
        updates["assigneeName"] = await _assignee_name(db, str(updates["assigneeId"]))
    if updates:
        updates["updatedAt"] = utc_now()
        await db.tasks.update_one({"_id": parse_object_id(task_id)}, {"$set": updates})

    doc = await get_doc_or_404(db.tasks, task_id)
    new_assignee = updates.get("assigneeId")
    if new_assignee and str(new_assignee) != existing.get("assigneeId"):
        await notify_user(
            db,
            user_id=str(new_assignee),
            ntype="task_assigned",
            title=f"Task assigned: {doc.get('title', '')}",
            body=f"{user.get('name', 'Someone')} assigned you a task",
            link=f"{settings.frontend_origin.rstrip('/')}/tasks",
            client_id=str(doc.get("clientId", "")),
        )

    await log_audit(
        db, user=user, action="update", resource="tasks", resource_id=task_id,
        client_id=str(existing.get("clientId", "")),
    )
    return TaskRead.model_validate(doc)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.tasks, task_id)
    await db.tasks.delete_one({"_id": parse_object_id(task_id)})
    await log_audit(
        db, user=user, action="delete", resource="tasks", resource_id=task_id,
        client_id=str(existing.get("clientId", "")),
    )
