"""Email templates API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.email_template import (
    EmailTemplateCreate,
    EmailTemplateRead,
    EmailTemplateUpdate,
)
from app.services.audit import log_audit
from app.services.email_html import compile_blocks_to_html
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/email-templates", tags=["email-templates"])


@router.get("", response_model=PaginatedResponse[EmailTemplateRead])
async def list_templates(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[EmailTemplateRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    docs, total = await paginate(
        db.email_templates, query, page, page_size, sort=[("name", 1)]
    )
    return build_paginated_response(docs, total, page, page_size, EmailTemplateRead)


@router.post("", response_model=EmailTemplateRead, status_code=status.HTTP_201_CREATED)
async def create_template(
    payload: EmailTemplateCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailTemplateRead:
    doc = model_to_doc(payload)
    if not doc.get("html") and doc.get("blocks"):
        doc["html"] = compile_blocks_to_html(doc["blocks"])
    doc["createdAt"] = utc_now()
    result = await db.email_templates.insert_one(doc)
    tid = str(result.inserted_id)
    await log_audit(
        db, user=user, action="create", resource="email_templates",
        resource_id=tid, client_id=payload.client_id,
    )
    return EmailTemplateRead.model_validate(await get_doc_or_404(db.email_templates, tid))


@router.get("/{template_id}", response_model=EmailTemplateRead)
async def get_template(
    template_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailTemplateRead:
    return EmailTemplateRead.model_validate(
        await get_doc_or_404(db.email_templates, template_id)
    )


@router.patch("/{template_id}", response_model=EmailTemplateRead)
async def update_template(
    template_id: str,
    payload: EmailTemplateUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EmailTemplateRead:
    existing = await get_doc_or_404(db.email_templates, template_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if updates.get("blocks") and not updates.get("html"):
        updates["html"] = compile_blocks_to_html(updates["blocks"])
    if updates:
        await db.email_templates.update_one(
            {"_id": parse_object_id(template_id)}, {"$set": updates}
        )
        await log_audit(
            db, user=user, action="update", resource="email_templates",
            resource_id=template_id, client_id=str(existing.get("clientId", "")),
        )
    return EmailTemplateRead.model_validate(
        await get_doc_or_404(db.email_templates, template_id)
    )


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.email_templates, template_id)
    await db.email_templates.delete_one({"_id": parse_object_id(template_id)})
    await log_audit(
        db, user=user, action="delete", resource="email_templates",
        resource_id=template_id, client_id=str(existing.get("clientId", "")),
    )
