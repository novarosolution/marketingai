"""Convert accepted estimates to invoices."""

from __future__ import annotations

from datetime import timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.invoice_helpers import compute_totals, next_invoice_number
from app.utils.crud import get_doc_or_404, parse_object_id


async def convert_estimate_to_invoice(
    db: AsyncIOMotorDatabase,
    estimate_id: str,
    *,
    due_days: int = 14,
) -> dict:
    estimate = await get_doc_or_404(db.estimates, estimate_id)
    if estimate.get("status") == "converted" and estimate.get("invoiceId"):
        existing = await db.invoices.find_one({"_id": estimate["invoiceId"]})
        if existing:
            return existing

    client_id = str(estimate["clientId"])
    now = utc_now()
    items, subtotal, tax, amount = compute_totals(
        estimate.get("items") or [],
        float(estimate.get("taxRate", 18)),
    )
    invoice_number = await next_invoice_number(db, client_id)
    doc = {
        "clientId": estimate["clientId"],
        "contactId": estimate["contactId"],
        "invoiceNumber": invoice_number,
        "items": items,
        "subtotal": subtotal,
        "tax": tax,
        "taxRate": estimate.get("taxRate", 18),
        "amount": amount,
        "currency": estimate.get("currency", "INR"),
        "status": "draft",
        "dueDate": now + timedelta(days=due_days),
        "paymentLink": "",
        "paymentProvider": "mock",
        "providerPaymentId": "",
        "contactName": estimate.get("contactName", ""),
        "notes": f"Converted from {estimate.get('estimateNumber', '')}",
        "sentAt": None,
        "paidAt": None,
        "createdAt": now,
        "updatedAt": now,
    }
    result = await db.invoices.insert_one(doc)
    invoice_id = result.inserted_id
    await db.estimates.update_one(
        {"_id": parse_object_id(estimate_id)},
        {
            "$set": {
                "status": "converted",
                "invoiceId": invoice_id,
                "updatedAt": now,
            }
        },
    )
    doc["_id"] = invoice_id
    return doc
