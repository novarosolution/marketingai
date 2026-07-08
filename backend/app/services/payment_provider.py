"""Razorpay + Stripe payment link creation and webhook handling."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
from typing import Any, Literal

import httpx

from app.config import settings
from app.models.common import utc_now
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

ProviderName = Literal["razorpay", "stripe", "mock"]


class PaymentError(Exception):
    pass


def _pick_provider(preferred: str | None = None) -> ProviderName:
    pref = (preferred or "").lower()
    if pref == "stripe" and settings.stripe_secret_key:
        return "stripe"
    if pref == "razorpay" and settings.razorpay_key_id and settings.razorpay_key_secret:
        return "razorpay"
    if settings.razorpay_key_id and settings.razorpay_key_secret:
        return "razorpay"
    if settings.stripe_secret_key:
        return "stripe"
    return "mock"


async def create_payment_link(
    *,
    invoice_id: str,
    amount: float,
    currency: str,
    description: str,
    customer_name: str,
    customer_email: str,
    customer_phone: str,
    preferred_provider: str | None = None,
) -> dict[str, str]:
    provider = _pick_provider(preferred_provider)
    amount_paise = int(round(amount * 100))
    if provider == "mock":
        link_id = f"mock_{secrets.token_hex(8)}"
        link = f"{settings.frontend_origin.rstrip('/')}/pay/mock/{link_id}?invoice={invoice_id}"
        return {"provider": "mock", "paymentLink": link, "providerPaymentId": link_id}

    if provider == "razorpay":
        return await _create_razorpay_link(
            invoice_id=invoice_id,
            amount_paise=amount_paise,
            currency=currency,
            description=description,
            customer_name=customer_name,
            customer_email=customer_email,
            customer_phone=customer_phone,
        )

    return await _create_stripe_link(
        invoice_id=invoice_id,
        amount_paise=amount_paise,
        currency=currency.lower(),
        description=description,
        customer_email=customer_email,
    )


async def _create_razorpay_link(
    *,
    invoice_id: str,
    amount_paise: int,
    currency: str,
    description: str,
    customer_name: str,
    customer_email: str,
    customer_phone: str,
) -> dict[str, str]:
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise PaymentError("Razorpay keys not configured")

    payload: dict[str, Any] = {
        "amount": amount_paise,
        "currency": currency.upper(),
        "description": description[:255],
        "reference_id": invoice_id,
        "notes": {"invoice_id": invoice_id},
        "callback_url": f"{settings.frontend_origin.rstrip('/')}/invoices?paid={invoice_id}",
        "callback_method": "get",
    }
    customer: dict[str, str] = {}
    if customer_name:
        customer["name"] = customer_name
    if customer_email:
        customer["email"] = customer_email
    if customer_phone:
        customer["contact"] = customer_phone
    if customer:
        payload["customer"] = customer

    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            "https://api.razorpay.com/v1/payment_links",
            json=payload,
            auth=(settings.razorpay_key_id, settings.razorpay_key_secret),
        )
    if res.status_code >= 400:
        raise PaymentError(f"Razorpay error: {res.text[:200]}")
    data = res.json()
    return {
        "provider": "razorpay",
        "paymentLink": data.get("short_url") or data.get("url", ""),
        "providerPaymentId": data.get("id", ""),
    }


async def _create_stripe_link(
    *,
    invoice_id: str,
    amount_paise: int,
    currency: str,
    description: str,
    customer_email: str,
) -> dict[str, str]:
    if not settings.stripe_secret_key:
        raise PaymentError("Stripe secret key not configured")

    form: dict[str, str] = {
        "line_items[0][price_data][currency]": currency,
        "line_items[0][price_data][product_data][name]": description[:255],
        "line_items[0][price_data][unit_amount]": str(amount_paise),
        "line_items[0][quantity]": "1",
        "metadata[invoice_id]": invoice_id,
        "after_completion[type]": "redirect",
        "after_completion[redirect][url]": (
            f"{settings.frontend_origin.rstrip('/')}/invoices?paid={invoice_id}"
        ),
    }
    if customer_email:
        form["metadata[customer_email]"] = customer_email

    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            "https://api.stripe.com/v1/payment_links",
            data=form,
            headers={"Authorization": f"Bearer {settings.stripe_secret_key}"},
        )
    if res.status_code >= 400:
        raise PaymentError(f"Stripe error: {res.text[:200]}")
    data = res.json()
    return {
        "provider": "stripe",
        "paymentLink": data.get("url", ""),
        "providerPaymentId": data.get("id", ""),
    }


def verify_razorpay_signature(body: bytes, signature: str) -> bool:
    if not settings.razorpay_configured():
        logger.warning("Razorpay not configured — ignoring payment webhook")
        return False
    secret = settings.razorpay_webhook_secret
    if not secret:
        logger.error("RAZORPAY_WEBHOOK_SECRET required when Razorpay is configured")
        return False
    if not signature:
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_stripe_signature(body: bytes, signature_header: str) -> bool:
    if not settings.stripe_configured():
        logger.warning("Stripe not configured — ignoring payment webhook")
        return False
    secret = settings.stripe_webhook_secret
    if not secret:
        logger.error("STRIPE_WEBHOOK_SECRET required when Stripe is configured")
        return False
    if not signature_header:
        return False
    parts = dict(p.split("=", 1) for p in signature_header.split(",") if "=" in p)
    timestamp = parts.get("t", "")
    sig = parts.get("v1", "")
    if not timestamp or not sig:
        return False
    signed = f"{timestamp}.{body.decode()}"
    expected = hmac.new(secret.encode(), signed.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


async def handle_razorpay_webhook(db, body: bytes) -> dict:
    payload = json.loads(body)
    event = payload.get("event", "")
    invoice_id = ""

    if event == "payment_link.paid":
        entity = payload.get("payload", {}).get("payment_link", {}).get("entity", {})
        notes = entity.get("notes") or {}
        invoice_id = notes.get("invoice_id") or entity.get("reference_id", "")
    elif event == "payment.captured":
        entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        notes = entity.get("notes") or {}
        invoice_id = notes.get("invoice_id", "")

    if invoice_id:
        await _mark_invoice_paid(db, invoice_id)
        return {"handled": True, "invoiceId": invoice_id, "event": event}
    return {"handled": False, "event": event}


async def handle_stripe_webhook(db, body: bytes) -> dict:
    payload = json.loads(body)
    event_type = payload.get("type", "")
    invoice_id = ""

    if event_type == "checkout.session.completed":
        obj = payload.get("data", {}).get("object", {})
        invoice_id = (obj.get("metadata") or {}).get("invoice_id", "")
    elif event_type == "payment_intent.succeeded":
        obj = payload.get("data", {}).get("object", {})
        invoice_id = (obj.get("metadata") or {}).get("invoice_id", "")

    if invoice_id:
        await _mark_invoice_paid(db, invoice_id)
        return {"handled": True, "invoiceId": invoice_id, "event": event_type}
    return {"handled": False, "event": event_type}


async def _mark_invoice_paid(db, invoice_id: str) -> None:
    now = utc_now()
    inv = await db.invoices.find_one({"_id": parse_object_id(invoice_id)})
    await db.invoices.update_one(
        {"_id": parse_object_id(invoice_id)},
        {"$set": {"status": "paid", "paidAt": now, "updatedAt": now}},
    )
    logger.info("Invoice %s marked paid via webhook", invoice_id)

    if inv:
        from app.services.flow_orchestrator import emit_flow_event

        contact_id = str(inv["contactId"]) if inv.get("contactId") else None
        await emit_flow_event(
            db,
            event_type="invoice.paid",
            client_id=str(inv["clientId"]),
            contact_id=contact_id,
            payload={"invoiceId": invoice_id, "invoiceNumber": inv.get("invoiceNumber", "")},
        )
