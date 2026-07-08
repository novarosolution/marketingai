"""Public forms and landing pages (no auth)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.models.form import FormRead, FormSubmitPayload, FormSubmitResponse
from app.models.funnel import FunnelEventPayload
from app.models.landing_page import LandingPageRead
from app.models.appointment import PublicBookingRequest
from app.services.appointment_booking import book_appointment, get_availability_by_slug
from app.services.appointment_slots import get_available_slots
from app.services.form_submit import process_form_submit
from app.services.email_tracking import PIXEL_GIF, record_click, record_open, record_unsubscribe
from app.services.funnel_tracking import record_funnel_event, track_step_by_ref
from app.services.messaging import find_contact_by_phone, handle_inbound
from app.services.workflow_engine import emit_workflow_event
from app.utils.crud import get_doc_or_404, parse_object_id, serialize_doc

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/forms/{form_id}", response_model=FormRead)
async def get_public_form(
    form_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FormRead:
    doc = await get_doc_or_404(db.forms, form_id)
    return FormRead.model_validate(doc)


@router.post("/forms/{form_id}/submit", response_model=FormSubmitResponse)
async def submit_public_form(
    form_id: str,
    payload: FormSubmitPayload,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FormSubmitResponse:
    form_doc = await db.forms.find_one({"_id": parse_object_id(form_id, "formId")})
    if form_doc is None:
        raise HTTPException(status_code=404, detail="Form not found")
    form = serialize_doc(form_doc)

    try:
        contact_id, message = await process_form_submit(
            db,
            form=form,
            data=payload.data,
            consent_given=payload.consent_given,
            source=payload.source,
            session_id=payload.session_id,
            utm={
                k: v
                for k, v in {
                    "source": payload.utm_source,
                    "medium": payload.utm_medium,
                    "campaign": payload.utm_campaign,
                    "content": payload.utm_content,
                    "term": payload.utm_term,
                }.items()
                if v
            }
            or None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if payload.session_id:
        await track_step_by_ref(
            db,
            client_id=str(form["clientId"]),
            step_type="form",
            ref=form_id,
            session_id=payload.session_id,
            event="complete",
            contact_id=contact_id,
        )
        from app.services.attribution import record_touch, record_conversion

        await record_touch(
            db,
            client_id=str(form["clientId"]),
            channel="form",
            source=payload.source or f"form:{form.get('name', form_id)}",
            session_id=payload.session_id,
            contact_id=contact_id,
            touch_type="submit",
        )
        await record_conversion(
            db,
            client_id=str(form["clientId"]),
            contact_id=contact_id,
            session_id=payload.session_id,
            value=1,
        )

    settings = form.get("settings") or {}
    return FormSubmitResponse(
        success=True,
        contactId=contact_id,
        message=message,
    )


@router.get("/landing-pages/{slug}", response_model=LandingPageRead)
async def get_public_landing_page(
    slug: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> LandingPageRead:
    doc = await db.landing_pages.find_one({"slug": slug.lower(), "published": True})
    if doc is None:
        raise HTTPException(status_code=404, detail="Page not found")
    return LandingPageRead.model_validate(serialize_doc(doc))


@router.post("/funnel-events", status_code=status.HTTP_204_NO_CONTENT)
async def record_public_funnel_event(
    payload: FunnelEventPayload,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    funnel = await db.funnels.find_one({"_id": parse_object_id(payload.funnel_id, "funnelId")})
    if funnel is None:
        raise HTTPException(status_code=404, detail="Funnel not found")
    if payload.step_index >= len(funnel.get("steps", [])):
        raise HTTPException(status_code=400, detail="Invalid step index")
    await record_funnel_event(
        db,
        funnel_id=payload.funnel_id,
        client_id=str(funnel["clientId"]),
        step_index=payload.step_index,
        session_id=payload.session_id,
        event=payload.event,
        contact_id=payload.contact_id,
    )


@router.get("/email/open/{token}.gif")
async def email_open_pixel(
    token: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    await record_open(db, token)
    return Response(
        content=PIXEL_GIF,
        media_type="image/gif",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
    )


@router.get("/email/click/{token}")
async def email_click_redirect(
    token: str,
    url: str = Query(...),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RedirectResponse:
    target = await record_click(db, token, url)
    return RedirectResponse(url=target or url, status_code=302)


@router.get("/email/unsubscribe/{token}", response_class=HTMLResponse)
async def email_unsubscribe(
    token: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> HTMLResponse:
    doc = await record_unsubscribe(db, token)
    if not doc:
        return HTMLResponse("<h1>Invalid unsubscribe link</h1>", status_code=404)
    return HTMLResponse(
        "<html><body style='font-family:sans-serif;text-align:center;padding:48px'>"
        "<h1>You've been unsubscribed</h1>"
        "<p>You will no longer receive marketing emails from us.</p>"
        "</body></html>"
    )


@router.get("/webhooks/meta")
async def meta_webhook_verify(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
) -> int:
    from app.services.webhook_security import verify_hub_challenge

    return verify_hub_challenge(
        mode=hub_mode,
        token=hub_verify_token,
        challenge=hub_challenge,
    )


@router.post("/webhooks/meta")
async def meta_webhook_inbound(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    import json

    from app.services.meta_webhooks import process_meta_webhook
    from app.services.webhook_security import require_meta_signature

    body = await require_meta_signature(request)
    payload = json.loads(body)
    from app.services.webhook_receipts import record_webhook_receipt

    await record_webhook_receipt(db, webhook_id="meta", provider="Meta")
    return await process_meta_webhook(db, payload)


@router.get("/webhooks/whatsapp")
async def whatsapp_webhook_verify(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
) -> int:
    from app.services.webhook_security import verify_hub_challenge

    return verify_hub_challenge(
        mode=hub_mode,
        token=hub_verify_token,
        challenge=hub_challenge,
    )


@router.post("/webhooks/whatsapp")
async def whatsapp_webhook_inbound(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    import json

    from app.services.meta_webhooks import process_meta_webhook
    from app.services.webhook_security import require_meta_signature

    body = await require_meta_signature(request)
    payload = json.loads(body)
    from app.services.webhook_receipts import record_webhook_receipt

    await record_webhook_receipt(db, webhook_id="whatsapp", provider="WhatsApp")
    return await process_meta_webhook(db, payload)
async def twilio_sms_inbound(
    request: Request,
    From: str = Form(default=""),
    Body: str = Form(default=""),
    MessageSid: str = Form(default=""),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> HTMLResponse:
    from app.services.webhook_security import public_webhook_url, verify_twilio_signature

    params = {"From": From, "Body": Body, "MessageSid": MessageSid}
    url = public_webhook_url("/api/public/webhooks/sms/twilio")
    signature = request.headers.get("X-Twilio-Signature")
    if not verify_twilio_signature(url=url, params=params, signature=signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    from app.services.webhook_receipts import record_webhook_receipt

    await record_webhook_receipt(db, webhook_id="sms_twilio", provider="Twilio")

    contact = await find_contact_by_phone(db, client_id=None, phone=From)
    if contact:
        await handle_inbound(
            db,
            client_id=str(contact["clientId"]),
            phone=From,
            channel="sms",
            body=Body,
            external_id=MessageSid or None,
        )
    return HTMLResponse("<Response></Response>", media_type="application/xml")


@router.post("/webhooks/sms/msg91")
async def msg91_sms_inbound(
    request: Request,
    token: str = Query(default=""),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str]:
    from app.services.webhook_security import verify_msg91_webhook

    auth = token or request.headers.get("X-MSG91-Token", "")
    if not verify_msg91_webhook(auth):
        raise HTTPException(status_code=403, detail="Invalid MSG91 webhook token")

    from app.services.webhook_receipts import record_webhook_receipt

    await record_webhook_receipt(db, webhook_id="sms_msg91", provider="MSG91")

    try:
        payload = await request.json()
    except Exception:
        payload = {}

    phone = payload.get("mobile") or payload.get("sender") or payload.get("from", "")
    body = payload.get("text") or payload.get("message") or payload.get("body", "")
    external_id = payload.get("request_id") or payload.get("id")

    contact = await find_contact_by_phone(db, client_id=None, phone=str(phone))
    if contact and body:
        await handle_inbound(
            db,
            client_id=str(contact["clientId"]),
            phone=str(phone),
            channel="sms",
            body=str(body),
            external_id=str(external_id) if external_id else None,
        )
    return {"status": "ok"}


@router.post("/webhooks/workflows/{workflow_id}")
async def workflow_webhook_trigger(
    workflow_id: str,
    payload: dict | None = None,
    key: str = Query(default=""),
    contact_id: str = Query(default="", alias="contactId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str | list[str]]:
    wf = await get_doc_or_404(db.workflows, workflow_id)
    if not wf.get("active"):
        raise HTTPException(status_code=400, detail="Workflow is not active")
    trigger = wf.get("trigger") or {}
    if trigger.get("type") != "webhook":
        raise HTTPException(status_code=400, detail="Workflow trigger is not webhook")

    cfg_key = (trigger.get("config") or {}).get("key", "")
    if not cfg_key:
        raise HTTPException(status_code=403, detail="Webhook key not configured")
    from app.services.webhook_security import verify_workflow_webhook_key

    if not verify_workflow_webhook_key(key, cfg_key):
        raise HTTPException(status_code=403, detail="Invalid webhook key")

    if not contact_id:
        raise HTTPException(status_code=400, detail="contactId query param required")

    enrolled = await emit_workflow_event(
        db,
        client_id=str(wf["clientId"]),
        trigger_type="webhook",
        contact_id=contact_id,
        event={"key": key, "payload": payload or {}},
    )
    return {"status": "ok", "enrollmentIds": enrolled}


@router.get("/booking/{slug}")
async def public_booking_info(
    slug: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from datetime import date

    avail = await get_availability_by_slug(db, slug.lower())
    client = await db.clients.find_one({"_id": avail["clientId"]})
    branding = None
    if client:
        from app.services.brand_resolver import resolve_client_branding

        bundle = await resolve_client_branding(db, client_id=str(client["_id"]))
        branding = bundle.model_dump(by_alias=True)
    return {
        "slug": avail.get("bookingSlug"),
        "businessName": client.get("name", "") if client else "",
        "timezone": avail.get("timezone", "Asia/Kolkata"),
        "services": avail.get("services") or [],
        "slotDurationMinutes": avail.get("slotDurationMinutes", 30),
        "branding": branding,
    }


@router.get("/booking/{slug}/slots")
async def public_booking_slots(
    slug: str,
    day: str = Query(..., description="YYYY-MM-DD"),
    service: str = Query(...),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from datetime import date

    avail = await get_availability_by_slug(db, slug.lower())
    client_id = str(avail["clientId"])
    try:
        d = date.fromisoformat(day)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid date") from exc
    slots = await get_available_slots(
        db, client_id=client_id, availability=avail, day=d, service=service
    )
    return {"slots": [s.isoformat() for s in slots]}


@router.post("/booking/{slug}")
async def public_book_booking(
    slug: str,
    payload: PublicBookingRequest,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    doc = await book_appointment(
        db,
        slug=slug.lower(),
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        service=payload.service,
        start=payload.start,
        consent=payload.consent,
    )
    return {
        "success": True,
        "appointmentId": str(doc["_id"]),
        "start": doc["start"].isoformat() if hasattr(doc["start"], "isoformat") else str(doc["start"]),
        "service": doc.get("service"),
    }


@router.post("/webhooks/razorpay")
async def razorpay_webhook(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from app.services.payment_provider import handle_razorpay_webhook, verify_razorpay_signature

    body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")
    if not verify_razorpay_signature(body, signature):
        raise HTTPException(status_code=400, detail="Invalid signature")
    from app.services.webhook_receipts import record_webhook_receipt

    await record_webhook_receipt(db, webhook_id="razorpay", provider="Razorpay")
    return await handle_razorpay_webhook(db, body)


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from app.services.payment_provider import handle_stripe_webhook, verify_stripe_signature

    body = await request.body()
    signature = request.headers.get("stripe-signature", "")
    if not verify_stripe_signature(body, signature):
        raise HTTPException(status_code=400, detail="Invalid signature")
    from app.services.webhook_receipts import record_webhook_receipt

    await record_webhook_receipt(db, webhook_id="stripe", provider="Stripe")
    return await handle_stripe_webhook(db, body)


@router.get("/branding/agency")
async def public_agency_branding(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from app.services.brand_resolver import resolve_agency_branding_by_host
    from app.services.agency_branding_service import default_agency_branding, branding_to_read

    host = request.headers.get("host", "")
    try:
        bundle = await resolve_agency_branding_by_host(db, host=host)
    except Exception:
        return branding_to_read(default_agency_branding()).model_dump(by_alias=True)
    if not bundle:
        return branding_to_read(default_agency_branding()).model_dump(by_alias=True)
    return bundle.model_dump(by_alias=True)


@router.get("/branding/client/{slug}")
async def public_client_branding_by_slug(
    slug: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from app.services.brand_resolver import resolve_public_branding_by_slug

    bundle = await resolve_public_branding_by_slug(db, slug=slug.lower())
    if not bundle:
        raise HTTPException(status_code=404, detail="Client not found")
    return bundle.model_dump(by_alias=True)


@router.get("/portal/branding")
async def public_portal_branding(
    slug: str = Query(""),
    host: str = Query(""),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from app.services.portal_branding import resolve_portal_branding

    try:
        branding = await resolve_portal_branding(db, slug=slug, host=host)
    except Exception:
        branding = None
    if not branding:
        raise HTTPException(status_code=404, detail="Portal not found")
    return branding


@router.get("/reports/{token}")
async def public_report_info(
    token: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """Report share metadata for branded landing page (no PDF bytes)."""
    from datetime import UTC

    from app.models.common import utc_now

    doc = await db.report_shares.find_one({"token": token})
    if not doc:
        raise HTTPException(status_code=404, detail="Report link expired or invalid")
    expires = doc.get("expiresAt")
    if expires:
        exp = expires if expires.tzinfo else expires.replace(tzinfo=UTC)
        if exp < utc_now():
            raise HTTPException(status_code=404, detail="Report link expired or invalid")
    wl = doc.get("whiteLabel") or {}
    expires = doc.get("expiresAt")
    exp_iso = None
    if expires:
        exp = expires if expires.tzinfo else expires.replace(tzinfo=UTC)
        exp_iso = exp.isoformat()
    range_key = doc.get("range", "30d")
    range_label = {"7d": "7 days", "30d": "30 days", "90d": "90 days"}.get(range_key, range_key)
    return {
        "brandName": wl.get("brandName") or "Your business",
        "title": "Performance Report",
        "range": range_key,
        "rangeLabel": range_label,
        "logoUrl": wl.get("logoUrl") or "",
        "primaryColor": wl.get("accentColor") or wl.get("primaryColor") or "#2a6bff",
        "accentColor": wl.get("accentColor") or "#22d3ff",
        "hideVendorBranding": True,
        "expiresAt": exp_iso,
    }


@router.get("/reports/{token}/pdf")
async def public_report_pdf(
    token: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    from app.services.scheduled_reports import get_valid_share
    from app.services.report import build_report_html, html_to_pdf

    share = await get_valid_share(db, token)
    if not share:
        raise HTTPException(status_code=404, detail="Report link expired or invalid")
    client_id = str(share["clientId"])
    range_key = share.get("range", "30d")
    wl = share.get("whiteLabel") or {}
    try:
        html = await build_report_html(db, client_id, range_key, white_label=wl)
        pdf_bytes = html_to_pdf(html)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    brand = wl.get("brandName", "report").replace(" ", "-").lower()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{brand}-report.pdf"'},
    )


@router.get("/media/{client_id}/{filename}")
async def serve_media(client_id: str, filename: str) -> FileResponse:
    from app.services.storage import UPLOAD_ROOT

    path = (UPLOAD_ROOT / client_id / filename).resolve()
    root = UPLOAD_ROOT.resolve()
    if not str(path).startswith(str(root)) or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path)
