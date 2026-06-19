"""Estimate CRUD, send, and convert to invoice."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.estimate import (
    EstimateCreate,
    EstimateRead,
    EstimateSendRequest,
    EstimateUpdate,
)
from app.models.invoice import InvoiceRead
from app.services.audit import log_audit
from app.services.estimate_convert import convert_estimate_to_invoice
from app.services.invoice_helpers import compute_totals, next_estimate_number
from app.services.invoice_pdf import invoice_to_pdf
from app.services.invoice_send import send_estimate
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/estimates", tags=["estimates"])


@router.get("", response_model=PaginatedResponse[EstimateRead])
async def list_estimates(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[EstimateRead]:
    query: dict = {"clientId": parse_object_id(client_id)}
    if status_filter:
        query["status"] = status_filter
    docs, total = await paginate(
        db.estimates, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, EstimateRead)


@router.post("", response_model=EstimateRead, status_code=status.HTTP_201_CREATED)
async def create_estimate(
    payload: EstimateCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EstimateRead:
    contact = await get_doc_or_404(db.contacts, payload.contact_id)
    items, subtotal, tax, amount = compute_totals(payload.items, payload.tax_rate)
    now = utc_now()
    doc = model_to_doc(payload)
    doc["items"] = items
    doc["subtotal"] = subtotal
    doc["tax"] = tax
    doc["amount"] = amount
    doc["estimateNumber"] = await next_estimate_number(db, payload.client_id)
    doc["contactName"] = contact.get("name", "")
    doc["invoiceId"] = ""
    doc["sentAt"] = None
    doc["createdAt"] = now
    doc["updatedAt"] = now
    result = await db.estimates.insert_one(doc)
    created = await get_doc_or_404(db.estimates, str(result.inserted_id))
    await log_audit(
        db,
        user=user,
        action="create",
        resource="estimates",
        resource_id=str(result.inserted_id),
        client_id=payload.client_id,
    )
    return EstimateRead.model_validate(created)


@router.patch("/{estimate_id}", response_model=EstimateRead)
async def update_estimate(
    estimate_id: str,
    payload: EstimateUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> EstimateRead:
    existing = await get_doc_or_404(db.estimates, estimate_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if updates.get("contactId"):
        contact = await get_doc_or_404(db.contacts, str(updates["contactId"]))
        updates["contactName"] = contact.get("name", "")
    if "items" in updates or "taxRate" in updates:
        items = updates.get("items") or existing.get("items") or []
        tax_rate = updates.get("taxRate", existing.get("taxRate", 18))
        normalized, subtotal, tax, amount = compute_totals(items, float(tax_rate))
        updates["items"] = normalized
        updates["subtotal"] = subtotal
        updates["tax"] = tax
        updates["amount"] = amount
    if updates:
        updates["updatedAt"] = utc_now()
        await db.estimates.update_one(
            {"_id": parse_object_id(estimate_id)},
            {"$set": updates},
        )
    doc = await get_doc_or_404(db.estimates, estimate_id)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="estimates",
        resource_id=estimate_id,
        client_id=str(existing.get("clientId", "")),
    )
    return EstimateRead.model_validate(doc)


@router.post("/{estimate_id}/send")
async def send_estimate_endpoint(
    estimate_id: str,
    payload: EstimateSendRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    existing = await get_doc_or_404(db.estimates, estimate_id)
    results = await send_estimate(
        db,
        estimate_id=estimate_id,
        channels=payload.channels,
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="estimates",
        resource_id=estimate_id,
        client_id=str(existing.get("clientId", "")),
        meta={"op": "send", "channels": payload.channels},
    )
    return results


@router.post("/{estimate_id}/convert", response_model=InvoiceRead)
async def convert_to_invoice(
    estimate_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> InvoiceRead:
    existing = await get_doc_or_404(db.estimates, estimate_id)
    doc = await convert_estimate_to_invoice(db, estimate_id)
    created = await get_doc_or_404(db.invoices, str(doc["_id"]))
    await log_audit(
        db,
        user=user,
        action="create",
        resource="invoices",
        resource_id=str(doc["_id"]),
        client_id=str(existing.get("clientId", "")),
        meta={"op": "convert_from_estimate", "estimateId": estimate_id},
    )
    return InvoiceRead.model_validate(created)


@router.get("/{estimate_id}/pdf")
async def download_estimate_pdf(
    estimate_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> Response:
    estimate = await get_doc_or_404(db.estimates, estimate_id)
    client = await db.clients.find_one({"_id": estimate["clientId"]})
    pdf = invoice_to_pdf(
        doc_type="Estimate",
        number=estimate.get("estimateNumber", ""),
        business_name=(client or {}).get("name", "Novaro"),
        contact_name=estimate.get("contactName", ""),
        items=estimate.get("items") or [],
        subtotal=float(estimate.get("subtotal", 0)),
        tax=float(estimate.get("tax", 0)),
        tax_rate=float(estimate.get("taxRate", 18)),
        amount=float(estimate.get("amount", 0)),
        currency=estimate.get("currency", "INR"),
        due_or_valid=estimate.get("validUntil"),
        notes=estimate.get("notes", ""),
        status=estimate.get("status", ""),
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{estimate.get("estimateNumber", "estimate")}.pdf"'
        },
    )
