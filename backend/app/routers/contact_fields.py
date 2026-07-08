"""Per-client custom contact field definitions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.contact import ContactFieldDefinition, ContactFieldDefinitionRead
from app.services.audit import log_audit
from app.utils.crud import get_doc_or_404, model_to_doc, parse_object_id

router = APIRouter(prefix="/contact-fields", tags=["contact-fields"])


@router.get("", response_model=list[ContactFieldDefinitionRead])
async def list_field_definitions(
    client_id: str = Query(..., alias="clientId"),
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[ContactFieldDefinitionRead]:
    docs = await db.contact_field_definitions.find(
        {"clientId": parse_object_id(client_id)}
    ).sort("label", 1).to_list(100)
    return [ContactFieldDefinitionRead.model_validate(d) for d in docs]


@router.post("", response_model=ContactFieldDefinitionRead, status_code=status.HTTP_201_CREATED)
async def create_field_definition(
    payload: ContactFieldDefinition,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContactFieldDefinitionRead:
    key = payload.key.strip().lower().replace(" ", "_")
    if not key:
        raise HTTPException(status_code=400, detail="Field key required")
    existing = await db.contact_field_definitions.find_one(
        {"clientId": parse_object_id(payload.client_id), "key": key}
    )
    if existing:
        raise HTTPException(status_code=409, detail="Field key already exists")
    doc = model_to_doc(payload)
    doc["key"] = key
    result = await db.contact_field_definitions.insert_one(doc)
    fid = str(result.inserted_id)
    await log_audit(
        db,
        user=user,
        action="create",
        resource="contact_fields",
        resource_id=fid,
        client_id=payload.client_id,
    )
    created = await get_doc_or_404(db.contact_field_definitions, fid)
    return ContactFieldDefinitionRead.model_validate(created)


@router.delete("/{field_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_field_definition(
    field_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.contact_field_definitions, field_id)
    await db.contact_field_definitions.delete_one({"_id": parse_object_id(field_id)})
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="contact_fields",
        resource_id=field_id,
        client_id=str(existing.get("clientId", "")),
    )
