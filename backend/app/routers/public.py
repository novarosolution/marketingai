"""Public forms and landing pages (no auth)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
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


@router.get("/webhooks/whatsapp")
async def whatsapp_webhook_verify(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
) -> int:
    if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
        return int(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/webhooks/whatsapp")
async def whatsapp_webhook_inbound(
    payload: dict,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str]:
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            for msg in value.get("messages") or []:
                if msg.get("type") != "text":
                    continue
                phone = msg.get("from", "")
                body = (msg.get("text") or {}).get("body", "")
                external_id = msg.get("id")
                contact = await find_contact_by_phone(db, client_id=None, phone=phone)
                if not contact:
                    continue
                await handle_inbound(
                    db,
                    client_id=str(contact["clientId"]),
                    phone=phone,
                    channel="whatsapp",
                    body=body,
                    external_id=external_id,
                )
    return {"status": "ok"}


@router.post("/webhooks/sms/twilio")
async def twilio_sms_inbound(
    From: str = Form(default=""),
    Body: str = Form(default=""),
    MessageSid: str = Form(default=""),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> HTMLResponse:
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
    if cfg_key and cfg_key != key:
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
    return {
        "slug": avail.get("bookingSlug"),
        "businessName": client.get("name", "") if client else "",
        "timezone": avail.get("timezone", "Asia/Kolkata"),
        "services": avail.get("services") or [],
        "slotDurationMinutes": avail.get("slotDurationMinutes", 30),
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
    return await handle_stripe_webhook(db, body)


@router.get("/portal/branding")
async def public_portal_branding(
    slug: str = Query(""),
    host: str = Query(""),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from app.services.portal_branding import resolve_portal_branding

    branding = await resolve_portal_branding(db, slug=slug, host=host)
    if not branding:
        raise HTTPException(status_code=404, detail="Portal not found")
    return branding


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
