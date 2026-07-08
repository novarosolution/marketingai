"""Send invoices and estimates via WhatsApp, SMS, and email."""

from __future__ import annotations

import logging

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.services.brand_resolver import resolve_client_branding
from app.services.agency_branding_service import effective_email_from, get_team_agency_branding
from app.models.common import utc_now
from app.services.email_provider import send_email_with_attachment
from app.services.invoice_pdf import invoice_to_pdf
from app.services.messaging import has_channel_consent, send_outbound
from app.services.payment_provider import create_payment_link
from app.utils.crud import get_doc_or_404, parse_object_id

logger = logging.getLogger(__name__)


def _build_message(
    *,
    doc_type: str,
    number: str,
    business_name: str,
    amount: float,
    currency: str,
    due_label: str,
    due_str: str,
    payment_link: str,
) -> str:
    sym = "₹" if currency == "INR" else f"{currency} "
    lines = [
        f"Hi, here is your {doc_type.lower()} {number} from {business_name}.",
        f"Amount: {sym}{amount:,.2f}",
        f"{due_label}: {due_str}",
    ]
    if payment_link:
        lines.append(f"Pay online: {payment_link}")
    lines.append(f"— {business_name}")
    return "\n".join(lines)


async def send_invoice(
    db: AsyncIOMotorDatabase,
    *,
    invoice_id: str,
    channels: list[str],
    create_payment_link: bool = True,
    payment_provider: str = "razorpay",
) -> dict:
    invoice = await get_doc_or_404(db.invoices, invoice_id)
    client_id = str(invoice["clientId"])
    contact = await get_doc_or_404(db.contacts, str(invoice["contactId"]))
    client = await get_doc_or_404(db.clients, client_id)
    branding = await resolve_client_branding(db, client_id=client_id)
    business_name = branding.brand_name or client.get("name", "")
    team_id = client.get("teamId")
    agency = await get_team_agency_branding(db, team_id) if team_id else None
    email_from = effective_email_from(agency) if agency else settings.email_from

    payment_link = invoice.get("paymentLink", "")
    if create_payment_link and invoice.get("status") not in ("paid",) and not payment_link:
        try:
            link_result = await create_payment_link(
                invoice_id=invoice_id,
                amount=float(invoice.get("amount", 0)),
                currency=invoice.get("currency", "INR"),
                description=f"Invoice {invoice.get('invoiceNumber', '')}",
                customer_name=contact.get("name", ""),
                customer_email=contact.get("email", ""),
                customer_phone=contact.get("phone", ""),
                preferred_provider=payment_provider,
            )
            payment_link = link_result["paymentLink"]
            await db.invoices.update_one(
                {"_id": parse_object_id(invoice_id)},
                {
                    "$set": {
                        "paymentLink": payment_link,
                        "paymentProvider": link_result["provider"],
                        "providerPaymentId": link_result["providerPaymentId"],
                        "updatedAt": utc_now(),
                    }
                },
            )
        except Exception as exc:
            logger.exception("Payment link creation failed")
            link_result = {"error": str(exc)[:120]}
        else:
            link_result = {"paymentLink": payment_link}
    else:
        link_result = {"paymentLink": payment_link}

    due = invoice.get("dueDate")
    due_str = due.strftime("%d %b %Y") if hasattr(due, "strftime") else str(due)
    body = _build_message(
        doc_type="Invoice",
        number=invoice.get("invoiceNumber", ""),
        business_name=business_name,
        amount=float(invoice.get("amount", 0)),
        currency=invoice.get("currency", "INR"),
        due_label="Due date",
        due_str=due_str,
        payment_link=payment_link,
    )

    pdf = invoice_to_pdf(
        doc_type="Invoice",
        number=invoice.get("invoiceNumber", ""),
        business_name=business_name,
        contact_name=contact.get("name", ""),
        items=invoice.get("items") or [],
        subtotal=float(invoice.get("subtotal", 0)),
        tax=float(invoice.get("tax", 0)),
        tax_rate=float(invoice.get("taxRate", 18)),
        amount=float(invoice.get("amount", 0)),
        currency=invoice.get("currency", "INR"),
        due_or_valid=due,
        notes=invoice.get("notes", ""),
        status=invoice.get("status", ""),
        logo_url=branding.logo_url,
        accent_color=branding.primary_color,
        footer_product=branding.product_name,
        footer_support=branding.support_email,
    )

    results: dict = {"payment": link_result}
    for channel in channels:
        try:
            if channel == "email":
                email = contact.get("email", "")
                if not email:
                    results["email"] = "no_email"
                    continue
                await send_email_with_attachment(
                    to=email,
                    subject=f"Invoice {invoice.get('invoiceNumber')} from {business_name}",
                    html=f"<p>{body.replace(chr(10), '<br/>')}</p>",
                    attachment_bytes=pdf,
                    attachment_name=f"{invoice.get('invoiceNumber', 'invoice')}.pdf",
                    from_email=email_from,
                )
                results["email"] = True
            elif channel in ("whatsapp", "sms"):
                if not has_channel_consent(contact, channel):
                    results[channel] = "no_consent"
                    continue
                await send_outbound(
                    db,
                    client_id=client_id,
                    contact_id=str(invoice["contactId"]),
                    channel=channel,
                    body=body[:1600],
                )
                results[channel] = True
        except Exception as exc:
            logger.exception("Invoice send failed on %s", channel)
            results[channel] = str(exc)[:120]

    now = utc_now()
    new_status = invoice.get("status")
    if new_status == "draft":
        new_status = "sent"
    await db.invoices.update_one(
        {"_id": parse_object_id(invoice_id)},
        {"$set": {"status": new_status, "sentAt": now, "updatedAt": now}},
    )

    from app.services.flow_orchestrator import emit_flow_event

    await emit_flow_event(
        db,
        event_type="invoice.sent",
        client_id=client_id,
        contact_id=str(invoice["contactId"]),
        payload={"invoiceId": invoice_id, "invoiceNumber": invoice.get("invoiceNumber", "")},
    )

    return results


async def send_estimate(
    db: AsyncIOMotorDatabase,
    *,
    estimate_id: str,
    channels: list[str],
) -> dict:
    estimate = await get_doc_or_404(db.estimates, estimate_id)
    client_id = str(estimate["clientId"])
    contact = await get_doc_or_404(db.contacts, str(estimate["contactId"]))
    client = await get_doc_or_404(db.clients, client_id)
    branding = await resolve_client_branding(db, client_id=client_id)
    business_name = branding.brand_name or client.get("name", "")
    team_id = client.get("teamId")
    agency = await get_team_agency_branding(db, team_id) if team_id else None
    email_from = effective_email_from(agency) if agency else settings.email_from

    valid = estimate.get("validUntil")
    valid_str = valid.strftime("%d %b %Y") if hasattr(valid, "strftime") else str(valid)
    body = _build_message(
        doc_type="Estimate",
        number=estimate.get("estimateNumber", ""),
        business_name=business_name,
        amount=float(estimate.get("amount", 0)),
        currency=estimate.get("currency", "INR"),
        due_label="Valid until",
        due_str=valid_str,
        payment_link="",
    )

    pdf = invoice_to_pdf(
        doc_type="Estimate",
        number=estimate.get("estimateNumber", ""),
        business_name=business_name,
        contact_name=contact.get("name", ""),
        items=estimate.get("items") or [],
        subtotal=float(estimate.get("subtotal", 0)),
        tax=float(estimate.get("tax", 0)),
        tax_rate=float(estimate.get("taxRate", 18)),
        amount=float(estimate.get("amount", 0)),
        currency=estimate.get("currency", "INR"),
        due_or_valid=valid,
        notes=estimate.get("notes", ""),
        status=estimate.get("status", ""),
        logo_url=branding.logo_url,
        accent_color=branding.primary_color,
        footer_product=branding.product_name,
        footer_support=branding.support_email,
    )

    results: dict = {}
    for channel in channels:
        try:
            if channel == "email":
                email = contact.get("email", "")
                if not email:
                    results["email"] = "no_email"
                    continue
                await send_email_with_attachment(
                    to=email,
                    subject=f"Estimate {estimate.get('estimateNumber')} from {business_name}",
                    html=f"<p>{body.replace(chr(10), '<br/>')}</p>",
                    attachment_bytes=pdf,
                    attachment_name=f"{estimate.get('estimateNumber', 'estimate')}.pdf",
                    from_email=email_from,
                )
                results["email"] = True
            elif channel in ("whatsapp", "sms"):
                if not has_channel_consent(contact, channel):
                    results[channel] = "no_consent"
                    continue
                await send_outbound(
                    db,
                    client_id=client_id,
                    contact_id=str(estimate["contactId"]),
                    channel=channel,
                    body=body[:1600],
                )
                results[channel] = True
        except Exception as exc:
            logger.exception("Estimate send failed on %s", channel)
            results[channel] = str(exc)[:120]

    now = utc_now()
    new_status = estimate.get("status")
    if new_status == "draft":
        new_status = "sent"
    await db.estimates.update_one(
        {"_id": parse_object_id(estimate_id)},
        {"$set": {"status": new_status, "sentAt": now, "updatedAt": now}},
    )
    return results
