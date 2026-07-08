"""Workflows CRUD and enrollments."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.workflow import (
    WorkflowCreate,
    WorkflowEnrollmentRead,
    WorkflowRead,
    WorkflowUpdate,
)
from app.services.audit import log_audit
from app.services.workflow_engine import enroll_contact, run_enrollment
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
    serialize_doc,
)

router = APIRouter(prefix="/workflows", tags=["workflows"])


async def _enrich_workflow(db: AsyncIOMotorDatabase, doc: dict) -> dict:
    s = serialize_doc(doc)
    wf_id = parse_object_id(str(s["_id"]))
    total = await db.workflow_enrollments.count_documents({"workflowId": wf_id})
    active = await db.workflow_enrollments.count_documents(
        {"workflowId": wf_id, "status": {"$in": ["active", "waiting"]}}
    )
    return {**s, "enrollmentCount": total, "activeEnrollments": active}


@router.get("", response_model=PaginatedResponse[WorkflowRead])
async def list_workflows(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[WorkflowRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    docs, total = await paginate(
        db.workflows, query, page, page_size, sort=[("createdAt", -1)]
    )
    items = [WorkflowRead.model_validate(await _enrich_workflow(db, d)) for d in docs]
    pages = (total + page_size - 1) // page_size if page_size else 0
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.post("", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    payload: WorkflowCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WorkflowRead:
    from app.services.billing import check_client_resource_limits, check_usage_limits
    from app.services.sub_account_usage import check_sub_account_limit, sub_account_id_for_client

    await check_usage_limits(db, user["teamId"], resource="workflows")
    await check_client_resource_limits(db, user["teamId"], payload.client_id, resource="workflows")
    sub_id = await sub_account_id_for_client(db, payload.client_id)
    if sub_id:
        await check_sub_account_limit(db, sub_id, "workflows")
    doc = model_to_doc(payload)
    doc["createdAt"] = utc_now()
    result = await db.workflows.insert_one(doc)
    wid = str(result.inserted_id)
    await log_audit(
        db,
        user=user,
        action="create",
        resource="workflows",
        resource_id=wid,
        client_id=payload.client_id,
    )
    return WorkflowRead.model_validate(
        await _enrich_workflow(db, await get_doc_or_404(db.workflows, wid))
    )


@router.get("/{workflow_id}", response_model=WorkflowRead)
async def get_workflow(
    workflow_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> WorkflowRead:
    doc = await get_doc_or_404(db.workflows, workflow_id)
    return WorkflowRead.model_validate(await _enrich_workflow(db, doc))


@router.patch("/{workflow_id}", response_model=WorkflowRead)
async def update_workflow(
    workflow_id: str,
    payload: WorkflowUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WorkflowRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if updates:
        await db.workflows.update_one(
            {"_id": parse_object_id(workflow_id)}, {"$set": updates}
        )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="workflows",
        resource_id=workflow_id,
    )
    doc = await get_doc_or_404(db.workflows, workflow_id)
    return WorkflowRead.model_validate(await _enrich_workflow(db, doc))


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(
    workflow_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    await get_doc_or_404(db.workflows, workflow_id)
    await db.workflows.delete_one({"_id": parse_object_id(workflow_id)})
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="workflows",
        resource_id=workflow_id,
    )


@router.get("/{workflow_id}/enrollments", response_model=PaginatedResponse[WorkflowEnrollmentRead])
async def list_enrollments(
    workflow_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[WorkflowEnrollmentRead]:
    await get_doc_or_404(db.workflows, workflow_id)
    query = {"workflowId": parse_object_id(workflow_id)}
    docs, total = await paginate(
        db.workflow_enrollments, query, page, page_size, sort=[("startedAt", -1)]
    )
    return build_paginated_response(
        docs, total, page, page_size, WorkflowEnrollmentRead
    )


@router.post("/{workflow_id}/enroll/{contact_id}", response_model=WorkflowEnrollmentRead)
async def manual_enroll(
    workflow_id: str,
    contact_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WorkflowEnrollmentRead:
    eid = await enroll_contact(db, workflow_id=workflow_id, contact_id=contact_id)
    if not eid:
        raise HTTPException(status_code=400, detail="Workflow inactive or already enrolled")
    await log_audit(
        db,
        user=user,
        action="enroll",
        resource="workflows",
        resource_id=workflow_id,
        meta={"contactId": contact_id},
    )
    return WorkflowEnrollmentRead.model_validate(
        serialize_doc(await get_doc_or_404(db.workflow_enrollments, eid))
    )


@router.post("/enrollments/{enrollment_id}/run", response_model=WorkflowEnrollmentRead)
async def retry_enrollment(
    enrollment_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WorkflowEnrollmentRead:
    await run_enrollment(db, enrollment_id)
    await log_audit(
        db,
        user=user,
        action="run",
        resource="workflow_enrollments",
        resource_id=enrollment_id,
    )
    return WorkflowEnrollmentRead.model_validate(
        await get_doc_or_404(db.workflow_enrollments, enrollment_id)
    )
