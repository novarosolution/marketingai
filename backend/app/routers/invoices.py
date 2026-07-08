"""Invoice CRUD, send, stats, and payment links."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.invoice import (
    InvoiceCreate,
    InvoiceRead,
    InvoiceSendRequest,
    InvoiceStatsResponse,
    InvoiceUpdate,
)
from app.models.common import PaginatedResponse, utc_now
from app.services.audit import log_audit
from app.services.invoice_helpers import (
    compute_totals,
    get_invoice_stats,
    next_invoice_number,
)
from app.services.invoice_pdf import invoice_to_pdf
from app.services.invoice_send import send_invoice
from app.services.payment_provider import create_payment_link
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.get("", response_model=PaginatedResponse[InvoiceRead])
async def list_invoices(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[InvoiceRead]:
    query: dict = {"clientId": parse_object_id(client_id)}
    if status_filter:
        query["status"] = status_filter
    docs, total = await paginate(
        db.invoices, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, InvoiceRead)


@router.get("/stats", response_model=InvoiceStatsResponse)
async def invoice_stats(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> InvoiceStatsResponse:
    stats = await get_invoice_stats(db, client_id)
    return InvoiceStatsResponse.model_validate(stats)


@router.post("", response_model=InvoiceRead, status_code=status.HTTP_201_CREATED)
async def create_invoice(
    payload: InvoiceCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> InvoiceRead:
    contact = await get_doc_or_404(db.contacts, payload.contact_id)
    items, subtotal, tax, amount = compute_totals(payload.items, payload.tax_rate)
    now = utc_now()
    doc = model_to_doc(payload)
    doc["items"] = items
    doc["subtotal"] = subtotal
    doc["tax"] = tax
    doc["amount"] = amount
    doc["invoiceNumber"] = await next_invoice_number(db, payload.client_id)
    doc["paymentLink"] = ""
    doc["paymentProvider"] = "mock"
    doc["providerPaymentId"] = ""
    doc["contactName"] = contact.get("name", "")
    doc["sentAt"] = None
    doc["paidAt"] = None
    doc["createdAt"] = now
    doc["updatedAt"] = now
    result = await db.invoices.insert_one(doc)
    created = await get_doc_or_404(db.invoices, str(result.inserted_id))
    await log_audit(
        db,
        user=user,
        action="create",
        resource="invoices",
        resource_id=str(result.inserted_id),
        client_id=payload.client_id,
    )
    return InvoiceRead.model_validate(created)


@router.patch("/{invoice_id}", response_model=InvoiceRead)
async def update_invoice(
    invoice_id: str,
    payload: InvoiceUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> InvoiceRead:
    existing = await get_doc_or_404(db.invoices, invoice_id)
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
        await db.invoices.update_one(
            {"_id": parse_object_id(invoice_id)},
            {"$set": updates},
        )
    doc = await get_doc_or_404(db.invoices, invoice_id)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="invoices",
        resource_id=invoice_id,
        client_id=str(existing.get("clientId", "")),
    )
    return InvoiceRead.model_validate(doc)


@router.post("/{invoice_id}/send")
async def send_invoice_endpoint(
    invoice_id: str,
    payload: InvoiceSendRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    existing = await get_doc_or_404(db.invoices, invoice_id)
    results = await send_invoice(
        db,
        invoice_id=invoice_id,
        channels=payload.channels,
        create_payment_link=payload.create_payment_link,
        payment_provider=payload.payment_provider,
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="invoices",
        resource_id=invoice_id,
        client_id=str(existing.get("clientId", "")),
        meta={"op": "send", "channels": payload.channels},
    )
    return results


@router.post("/{invoice_id}/payment-link")
async def create_invoice_payment_link(
    invoice_id: str,
    payment_provider: str = Query("razorpay", alias="paymentProvider"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    invoice = await get_doc_or_404(db.invoices, invoice_id)
    contact = await get_doc_or_404(db.contacts, str(invoice["contactId"]))
    result = await create_payment_link(
        invoice_id=invoice_id,
        amount=float(invoice.get("amount", 0)),
        currency=invoice.get("currency", "INR"),
        description=f"Invoice {invoice.get('invoiceNumber', '')}",
        customer_name=contact.get("name", ""),
        customer_email=contact.get("email", ""),
        customer_phone=contact.get("phone", ""),
        preferred_provider=payment_provider,
    )
    await db.invoices.update_one(
        {"_id": parse_object_id(invoice_id)},
        {
            "$set": {
                "paymentLink": result["paymentLink"],
                "paymentProvider": result["provider"],
                "providerPaymentId": result["providerPaymentId"],
                "updatedAt": utc_now(),
            }
        },
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="invoices",
        resource_id=invoice_id,
        meta={"op": "payment_link"},
    )
    return result


@router.post("/{invoice_id}/mark-paid", response_model=InvoiceRead)
async def mark_invoice_paid(
    invoice_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> InvoiceRead:
    existing = await get_doc_or_404(db.invoices, invoice_id)
    now = utc_now()
    await db.invoices.update_one(
        {"_id": parse_object_id(invoice_id)},
        {"$set": {"status": "paid", "paidAt": now, "updatedAt": now}},
    )
    doc = await get_doc_or_404(db.invoices, invoice_id)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="invoices",
        resource_id=invoice_id,
        client_id=str(existing.get("clientId", "")),
        meta={"op": "mark_paid"},
    )
    return InvoiceRead.model_validate(doc)


@router.get("/{invoice_id}/pdf")
async def download_invoice_pdf(
    invoice_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> Response:
    invoice = await get_doc_or_404(db.invoices, invoice_id)
    client = await db.clients.find_one({"_id": invoice["clientId"]})
    pdf = invoice_to_pdf(
        doc_type="Invoice",
        number=invoice.get("invoiceNumber", ""),
        business_name=(client or {}).get("name", "Novaro"),
        contact_name=invoice.get("contactName", ""),
        items=invoice.get("items") or [],
        subtotal=float(invoice.get("subtotal", 0)),
        tax=float(invoice.get("tax", 0)),
        tax_rate=float(invoice.get("taxRate", 18)),
        amount=float(invoice.get("amount", 0)),
        currency=invoice.get("currency", "INR"),
        due_or_valid=invoice.get("dueDate"),
        notes=invoice.get("notes", ""),
        status=invoice.get("status", ""),
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{invoice.get("invoiceNumber", "invoice")}.pdf"'
        },
    )
