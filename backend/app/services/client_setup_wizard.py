"""Client setup wizard — save progress, AI suggestions, finish onboarding."""

from __future__ import annotations

import json
import uuid
from datetime import date, timedelta

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.brand_profile import BrandProfileUpdate
from app.models.client_setup_wizard import (
    SETUP_WIZARD_STEPS,
    SetupWizardBasics,
    SetupWizardMeta,
    SetupWizardRead,
    SetupWizardStep,
    SetupWizardSummary,
    WebsiteSuggestResponse,
)
from app.models.common import utc_now
from app.services.ai_generator import generate_json
from app.services.ai_client_context import ROLE_COPY, build_client_system, prepare_client_ai
from app.services.brand_profile_merge import merge_brand_profile
from app.services.context import format_brand_profile
from app.services.website_fetch import fetch_website_text
from app.utils.crud import get_doc_or_404, parse_object_id, serialize_doc

SUGGEST_SYS = """You are Novaro onboarding assistant for a Gujarat digital marketing agency.
Extract factual marketing profile data from website text. If uncertain, leave fields empty.
Return ONLY valid JSON. Never invent specific prices unless stated on the site.
Reference Indian market context (₹, WhatsApp, local cities) when appropriate."""


def _step_index(step: SetupWizardStep) -> int:
    return SETUP_WIZARD_STEPS.index(step)


def _next_step(step: SetupWizardStep) -> SetupWizardStep | None:
    idx = _step_index(step)
    if idx + 1 >= len(SETUP_WIZARD_STEPS):
        return None
    return SETUP_WIZARD_STEPS[idx + 1]


def _default_wizard(mode: str = "new") -> dict:
    now = utc_now()
    return SetupWizardMeta(mode=mode, started_at=now, last_saved_at=now).model_dump(
        by_alias=True, mode="json"
    )


def _basics_from_client(doc: dict) -> SetupWizardBasics:
    profile = doc.get("brandProfile") or {}
    contact = doc.get("contact") or {}
    return SetupWizardBasics(
        name=doc.get("name", ""),
        industry=doc.get("industry", ""),
        type=doc.get("type", "service"),
        contact=contact,
        brandName=profile.get("brandName") or doc.get("name", ""),
        city=profile.get("city", ""),
        website=profile.get("website", ""),
        languages=profile.get("languages") or ["English", "Hindi"],
    )


def build_wizard_read(doc: dict) -> SetupWizardRead:
    wizard_raw = doc.get("setupWizard") or _default_wizard()
    wizard = SetupWizardMeta.model_validate(wizard_raw)
    profile = doc.get("brandProfile") or {}
    summary = SetupWizardSummary(
        clientId=str(doc["_id"]),
        name=doc.get("name", ""),
        brandName=profile.get("brandName") or doc.get("name", ""),
        industry=doc.get("industry", ""),
        city=profile.get("city", ""),
        website=profile.get("website", ""),
        offeringsCount=len(profile.get("offerings") or []),
        personasCount=len(profile.get("personas") or []),
        tone=(profile.get("voice") or {}).get("tone", ""),
        goals=(profile.get("goals") or {}).get("goals") or [],
        priorityChannels=(profile.get("goals") or {}).get("priorityChannels") or [],
        logoAssetId=profile.get("primaryLogoAssetId"),
        portalInvited=bool(wizard.portal_skipped is False and wizard.completed_steps and "portal" in wizard.completed_steps),
    )
    return SetupWizardRead(
        clientId=str(doc["_id"]),
        setupWizard=wizard,
        basics=_basics_from_client(doc),
        brandProfile=profile,
        brandNotes=doc.get("brandNotes", ""),
        summary=summary,
    )


async def list_in_progress(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    sub_account_id: str | None = None,
) -> list[dict]:
    query: dict = {"teamId": team_id, "status": "onboarding", "setupWizard": {"$exists": True}}
    if sub_account_id:
        query["subAccountId"] = parse_object_id(sub_account_id)
    docs = await db.clients.find(query).sort("setupWizard.lastSavedAt", -1).limit(20).to_list(20)
    items = []
    for d in docs:
        sw = d.get("setupWizard") or {}
        if sw.get("completedAt"):
            continue
        items.append(
            {
                "clientId": str(d["_id"]),
                "name": d.get("name", ""),
                "currentStep": sw.get("currentStep", "basics"),
                "lastSavedAt": sw.get("lastSavedAt"),
            }
        )
    return items


async def start_rerun(db: AsyncIOMotorDatabase, client_id: str) -> dict:
    doc = await get_doc_or_404(db.clients, client_id)
    now = utc_now()
    wizard = doc.get("setupWizard") or _default_wizard("rerun")
    wizard["mode"] = "rerun"
    wizard["currentStep"] = "basics"
    wizard["lastSavedAt"] = now.isoformat()
    wizard.pop("completedAt", None)
    await db.clients.update_one(
        {"_id": parse_object_id(client_id)},
        {"$set": {"setupWizard": wizard, "updatedAt": now}},
    )
    updated = await get_doc_or_404(db.clients, client_id)
    return serialize_doc(updated)


async def create_wizard_client(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    sub_account_id: str,
    basics: SetupWizardBasics,
) -> dict:
    now = utc_now()
    profile = {
        "brandName": basics.brand_name or basics.name,
        "city": basics.city,
        "website": basics.website,
        "languages": basics.languages,
    }
    doc = {
        "name": basics.name,
        "industry": basics.industry,
        "type": basics.type,
        "status": "onboarding",
        "contact": basics.contact.model_dump(by_alias=True, mode="json"),
        "brandNotes": "",
        "brandProfile": profile,
        "subAccountId": parse_object_id(sub_account_id),
        "teamId": team_id,
        "setupWizard": {
            **_default_wizard("new"),
            "completedSteps": ["basics"],
            "currentStep": "about",
        },
        "createdAt": now,
        "updatedAt": now,
    }
    result = await db.clients.insert_one(doc)
    created = await get_doc_or_404(db.clients, str(result.inserted_id))
    return serialize_doc(created)


async def save_wizard_step(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    step: SetupWizardStep,
    brand_profile: BrandProfileUpdate | None = None,
    brand_notes: str | None = None,
    connect_skipped: bool | None = None,
    portal_skipped: bool | None = None,
    basics: SetupWizardBasics | None = None,
) -> dict:
    doc = await get_doc_or_404(db.clients, client_id)
    wizard_raw = dict(doc.get("setupWizard") or _default_wizard())
    now = utc_now()

    updates: dict = {"updatedAt": now}
    if basics:
        updates["name"] = basics.name
        updates["industry"] = basics.industry
        updates["type"] = basics.type
        updates["contact"] = basics.contact.model_dump(by_alias=True, mode="json")
        current_profile = dict(doc.get("brandProfile") or {})
        current_profile.update(
            {
                "brandName": basics.brand_name or basics.name,
                "city": basics.city,
                "website": basics.website,
                "languages": basics.languages,
            }
        )
        updates["brandProfile"] = current_profile

    if brand_profile is not None:
        current_profile = dict(doc.get("brandProfile") or {})
        incoming = brand_profile.model_dump(by_alias=True, exclude_unset=True)
        updates["brandProfile"] = merge_brand_profile(current_profile, incoming)

    if brand_notes is not None:
        updates["brandNotes"] = brand_notes

    completed = list(wizard_raw.get("completedSteps") or [])
    if step not in completed:
        completed.append(step)
    wizard_raw["completedSteps"] = completed
    wizard_raw["lastSavedAt"] = now.isoformat()

    nxt = _next_step(step)
    if nxt:
        wizard_raw["currentStep"] = nxt

    if connect_skipped is not None:
        wizard_raw["connectSkipped"] = connect_skipped
    if portal_skipped is not None:
        wizard_raw["portalSkipped"] = portal_skipped

    updates["setupWizard"] = wizard_raw
    await db.clients.update_one({"_id": parse_object_id(client_id)}, {"$set": updates})
    updated = await get_doc_or_404(db.clients, client_id)
    return serialize_doc(updated)


async def suggest_from_website(
    db: AsyncIOMotorDatabase,
    client_id: str,
    website_url: str,
) -> WebsiteSuggestResponse:
    try:
        normalized, text = await fetch_website_text(website_url)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not read website: {exc}",
        ) from exc

    if len(text) < 80:
        raise HTTPException(
            status_code=400,
            detail="Website returned too little text — paste details manually or try another URL.",
        )

    client = await get_doc_or_404(db.clients, client_id)
    prompt = (
        f"Website URL: {normalized}\n\n"
        f"Page text excerpt:\n{text[:8000]}\n\n"
        "Return JSON:\n"
        "{\n"
        '  "oneLiner": "pitch under 300 chars",\n'
        '  "description": "2-4 sentences",\n'
        '  "mission": "optional",\n'
        '  "offerings": [{"name":"...","description":"...","priceMin":null,"priceMax":null,"currency":"INR"}],\n'
        '  "personas": [{"name":"...","location":"...","painPoints":["..."]}],\n'
        '  "usps": ["..."],\n'
        '  "competitors": ["name1","name2"],\n'
        '  "differentiator": "...",\n'
        '  "voice": {"tone":"...","doSay":["..."],"dontSay":["..."]},\n'
        '  "goals": {"goals":["..."],"monthlyBudgetInr":null,"priorityChannels":["Instagram Reels","WhatsApp"]}\n'
        "}"
    )
    pkg = await prepare_client_ai(db, client_id, include_metrics=False, include_activity=False)
    system = build_client_system(ROLE_COPY, pkg)
    data = await generate_json(prompt, system=SUGGEST_SYS + "\n\n" + system, max_tokens=2500)
    competitors = (data.get("competitors") or [])[:3]
    return WebsiteSuggestResponse(
        suggestionId=str(uuid.uuid4()),
        oneLiner=data.get("oneLiner", ""),
        description=data.get("description", ""),
        mission=data.get("mission", ""),
        offerings=data.get("offerings", [])[:8],
        personas=data.get("personas", [])[:4],
        usps=data.get("usps", [])[:6],
        competitors=competitors,
        differentiator=data.get("differentiator", ""),
        voice=data.get("voice") or {},
        goals=data.get("goals") or {},
        sourceExcerpt=text[:500],
    )


async def suggest_offerings_from_profile(
    db: AsyncIOMotorDatabase,
    client_id: str,
) -> list[dict]:
    client = await get_doc_or_404(db.clients, client_id)
    profile_text = format_brand_profile(
        client.get("brandProfile") or {},
        client,
    )
    prompt = (
        f"Based on this client profile, suggest 3-6 offerings with INR price ranges:\n{profile_text}\n\n"
        'Return JSON: {"offerings":[{"name":"...","description":"...","priceMin":1000,"priceMax":5000,"currency":"INR"}]}'
    )
    data = await generate_json(prompt, system=SUGGEST_SYS, max_tokens=1200)
    return data.get("offerings", [])[:8]


async def suggest_audience_from_profile(db: AsyncIOMotorDatabase, client_id: str) -> dict:
    client = await get_doc_or_404(db.clients, client_id)
    profile_text = format_brand_profile(client.get("brandProfile") or {}, client)
    prompt = (
        f"Suggest audience positioning for:\n{profile_text}\n\n"
        'Return JSON: {"personas":[{"name":"...","ageMin":25,"ageMax":45,"location":"...","painPoints":["..."]}],'
        '"usps":["..."],"competitors":["..."],"differentiator":"..."}'
    )
    data = await generate_json(prompt, system=SUGGEST_SYS, max_tokens=1500)
    data["competitors"] = (data.get("competitors") or [])[:3]
    return data


async def suggest_voice_from_profile(db: AsyncIOMotorDatabase, client_id: str) -> dict:
    client = await get_doc_or_404(db.clients, client_id)
    profile_text = format_brand_profile(client.get("brandProfile") or {}, client)
    prompt = (
        f"Suggest brand voice for Indian SMB marketing:\n{profile_text}\n\n"
        'Return JSON: {"tone":"...","doSay":["...","..."],"dontSay":["...","..."]}'
    )
    return await generate_json(prompt, system=SUGGEST_SYS, max_tokens=800)


async def extract_palette_from_asset(db, asset_id: str) -> list[dict[str, str]]:
    from app.services.asset_vision import _load_image_bytes
    from app.services.ai_service import async_call_claude, AIServiceError
    import base64

    asset = await get_doc_or_404(db.assets, asset_id)
    if asset.get("type") != "image":
        raise HTTPException(status_code=400, detail="Palette extraction requires an image asset")
    client_id = str(asset["clientId"])
    content, media = await _load_image_bytes(asset.get("url", ""), client_id)
    b64 = base64.standard_b64encode(content).decode("ascii")
    prompt = (
        "Extract a brand color palette from this logo/image. "
        'Return ONLY JSON: {"colors":[{"name":"Primary","hex":"#..."},{"name":"Accent","hex":"#..."}]} '
        "Provide 3-5 colors as 6-digit hex."
    )
    try:
        raw = await async_call_claude(
            [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media,
                                "data": b64,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
            system="You extract brand hex colors from marketing images.",
            max_tokens=400,
        )
        from app.services.ai_service import extract_json

        data = extract_json(raw)
        colors = data.get("colors") or []
        out = []
        for c in colors[:5]:
            hex_val = str(c.get("hex", "")).strip()
            if hex_val.startswith("#") and len(hex_val) >= 4:
                out.append({"name": str(c.get("name", "Color")), "hex": hex_val[:7]})
        return out or [{"name": "Primary", "hex": "#2A6BFF"}]
    except AIServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


async def seed_starter_calendar(db, client_id: str, user: dict) -> int:
    """Seed a starter week using client-aware content generation."""
    from app.services.ai_client_context import client_aware_json

    client = await get_doc_or_404(db.clients, client_id)
    profile_text = format_brand_profile(client.get("brandProfile") or {}, client)
    prompt = (
        f"Create a 7-day starter content calendar referencing real offerings:\n{profile_text}\n\n"
        'Return JSON array: [{"day":"MON","posts":[{"platform":"ig|fb|wa|google","idea":"...","caption":"..."}]}]'
    )
    try:
        data, _, _guardrails = await client_aware_json(db, client_id, ROLE_COPY, prompt, max_tokens=2500)
    except Exception:
        data = _fallback_week_plan(client)

    if not isinstance(data, list):
        data = _fallback_week_plan(client)

    week_of = date.today() - timedelta(days=date.today().weekday())
    client_oid = parse_object_id(client_id)
    count = 0
    for day_plan in data[:7]:
        day = day_plan.get("day", "MON")
        for post in day_plan.get("posts", [])[:2]:
            await db.content.insert_one(
                {
                    "clientId": client_oid,
                    "weekOf": week_of.isoformat(),
                    "day": day,
                    "platform": post.get("platform", "ig"),
                    "idea": post.get("idea", ""),
                    "caption": post.get("caption", ""),
                    "status": "idea",
                    "scheduledAt": None,
                    "source": "setup_wizard",
                    "createdAt": utc_now(),
                }
            )
            count += 1
    return count


def _fallback_week_plan(client: dict) -> list[dict]:
    name = client.get("name", "Client")
    offerings = (client.get("brandProfile") or {}).get("offerings") or []
    svc = offerings[0].get("name", "services") if offerings else "services"
    days = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
    return [
        {
            "day": d,
            "posts": [
                {
                    "platform": "ig" if i % 2 == 0 else "wa",
                    "idea": f"{name} — highlight {svc}",
                    "caption": f"Discover {svc} with {name}. Message us on WhatsApp to learn more.",
                }
            ],
        }
        for i, d in enumerate(days)
    ]


async def finish_wizard(
    db: AsyncIOMotorDatabase,
    client_id: str,
    user: dict,
) -> dict:
    doc = await get_doc_or_404(db.clients, client_id)
    now = utc_now()
    client_oid = parse_object_id(client_id)

    content_count = await seed_starter_calendar(db, client_id, user)

    briefing_id = None
    try:
        from app.services.ai_briefing import generate_daily_briefing

        briefing = await generate_daily_briefing(db, client_id=client_id, user=user, force=True)
        briefing_id = str(briefing.get("_id", "")) or None
    except Exception:
        pass

    existing_dash = await db.custom_dashboards.find_one({"clientId": client_oid})
    dashboard_created = False
    if not existing_dash:
        await db.custom_dashboards.insert_one(
            {
                "clientId": client_oid,
                "name": "Overview",
                "widgets": [
                    {"type": "kpi", "metric": "leads", "title": "Leads"},
                    {"type": "kpi", "metric": "roas", "title": "ROAS"},
                    {"type": "chart", "metric": "revenue", "title": "Revenue trend"},
                ],
                "createdAt": now,
            }
        )
        dashboard_created = True

    profile = doc.get("brandProfile") or {}
    voice = (profile.get("voice") or {}).get("tone", "")
    await db.brand_kits.update_one(
        {"clientId": client_oid},
        {
            "$set": {
                "voice": voice or doc.get("brandNotes", ""),
                "updatedAt": now,
            },
            "$setOnInsert": {
                "clientId": client_oid,
                "logos": [],
                "colors": [{"name": "Primary", "hex": "#2A6BFF"}],
                "fonts": [
                    {"name": "Heading", "family": "Space Grotesk", "role": "heading"},
                    {"name": "Body", "family": "Inter", "role": "body"},
                ],
            },
        },
        upsert=True,
    )

    wizard_raw = dict(doc.get("setupWizard") or _default_wizard())
    wizard_raw["currentStep"] = "review"
    wizard_raw["completedAt"] = now.isoformat()
    if "review" not in wizard_raw.get("completedSteps", []):
        wizard_raw.setdefault("completedSteps", []).append("review")

    await db.clients.update_one(
        {"_id": client_oid},
        {
            "$set": {
                "status": "active",
                "setupWizard": wizard_raw,
                "onboardingCompletedAt": now,
                "updatedAt": now,
            }
        },
    )

    try:
        from app.services.flow_orchestrator import emit_flow_event

        await emit_flow_event(
            db,
            event_type="client.onboarded",
            client_id=client_id,
            payload={"source": "setup_wizard"},
        )
    except Exception:
        pass

    return {
        "clientId": client_id,
        "status": "active",
        "contentItemsSeeded": content_count,
        "briefingId": briefing_id,
        "dashboardCreated": dashboard_created,
    }
