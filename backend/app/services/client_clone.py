"""Clone workflows, funnels, forms, landing pages, and content to a new client."""

from __future__ import annotations

import copy
import re
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import get_doc_or_404, parse_object_id


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]


def _strip_id(doc: dict) -> dict:
    d = copy.deepcopy(doc)
    d.pop("_id", None)
    d.pop("createdAt", None)
    d.pop("updatedAt", None)
    return d


async def clone_client_setup(
    db: AsyncIOMotorDatabase,
    *,
    source_client_id: str,
    target_client_id: str,
    include_workflows: bool = True,
    include_funnels: bool = True,
    include_content: bool = True,
) -> dict[str, int]:
    source_oid = parse_object_id(source_client_id)
    target_oid = parse_object_id(target_client_id)
    now = utc_now()
    counts: dict[str, int] = {}

    form_map: dict[str, Any] = {}
    forms = await db.forms.find({"clientId": source_oid}).to_list(200)
    for form in forms:
        old_id = str(form["_id"])
        doc = _strip_id(form)
        doc["clientId"] = target_oid
        doc["createdAt"] = now
        new_id = (await db.forms.insert_one(doc)).inserted_id
        form_map[old_id] = new_id
    counts["forms"] = len(form_map)

    page_map: dict[str, str] = {}
    slug_suffix = str(target_oid)[-6:]
    pages = await db.landing_pages.find({"clientId": source_oid}).to_list(200)
    for page in pages:
        old_id = str(page["_id"])
        doc = _strip_id(page)
        doc["clientId"] = target_oid
        if doc.get("formId") and str(doc["formId"]) in form_map:
            doc["formId"] = form_map[str(doc["formId"])]
        base_slug = doc.get("slug") or _slugify(doc.get("name", "page"))
        doc["slug"] = f"{base_slug}-{slug_suffix}"
        doc["published"] = False
        doc["createdAt"] = now
        new_id = (await db.landing_pages.insert_one(doc)).inserted_id
        page_map[old_id] = str(new_id)
    counts["landing_pages"] = len(page_map)

    if include_funnels:
        funnels = await db.funnels.find({"clientId": source_oid}).to_list(200)
        for funnel in funnels:
            doc = _strip_id(funnel)
            doc["clientId"] = target_oid
            for step in doc.get("steps") or []:
                ref = step.get("ref", "")
                if step.get("type") == "page" and ref in page_map:
                    step["ref"] = page_map[ref]
                elif step.get("type") == "form" and ref in form_map:
                    step["ref"] = str(form_map[ref])
            doc["createdAt"] = now
            await db.funnels.insert_one(doc)
        counts["funnels"] = len(funnels)

    if include_workflows:
        workflows = await db.workflows.find({"clientId": source_oid}).to_list(200)
        for wf in workflows:
            doc = _strip_id(wf)
            doc["clientId"] = target_oid
            doc["active"] = False
            trigger = doc.get("trigger") or {}
            cfg = trigger.get("config") or {}
            if cfg.get("formId") and str(cfg["formId"]) in form_map:
                cfg["formId"] = str(form_map[str(cfg["formId"])])
            for step in doc.get("steps") or []:
                sc = step.get("config") or {}
                if sc.get("formId") and str(sc["formId"]) in form_map:
                    sc["formId"] = str(form_map[str(sc["formId"])])
            doc["createdAt"] = now
            await db.workflows.insert_one(doc)
        counts["workflows"] = len(workflows)

    if include_content:
        content = await db.content.find({"clientId": source_oid}).to_list(500)
        for item in content:
            doc = _strip_id(item)
            doc["clientId"] = target_oid
            doc["status"] = "idea"
            doc["createdAt"] = now
            await db.content.insert_one(doc)
        counts["content"] = len(content)

    await db.clients.update_one(
        {"_id": target_oid},
        {"$set": {"clonedFromId": source_oid, "updatedAt": now}},
    )

    return counts


async def create_client_from_template(
    db: AsyncIOMotorDatabase,
    *,
    sub_account_id: str,
    template_client_id: str,
    team_id,
    name: str,
    industry: str,
    client_type: str,
    contact_email: str,
    contact_phone: str,
    include_workflows: bool,
    include_funnels: bool,
    include_content: bool,
) -> tuple[str, dict[str, int]]:
    from app.services.billing import check_limits_for_client_create

    await get_doc_or_404(db.sub_accounts, sub_account_id)
    template = await get_doc_or_404(db.clients, template_client_id)
    await check_limits_for_client_create(
        db,
        team_id,
        sub_account_id,
        extra_workflows=1 if include_workflows else 0,
        extra_funnels=1 if include_funnels else 0,
    )

    now = utc_now()
    slug = _slugify(name)
    doc = {
        "name": name,
        "industry": industry,
        "type": client_type,
        "status": "onboarding",
        "contact": {"email": contact_email, "phone": contact_phone, "whatsapp": contact_phone},
        "brandNotes": template.get("brandNotes", ""),
        "subAccountId": parse_object_id(sub_account_id),
        "teamId": template.get("teamId"),
        "portalSettings": {
            "enabled": True,
            "slug": slug,
            "customDomain": "",
            "customDomainVerified": False,
            "branding": {
                "brandName": name,
                "logoUrl": "",
                "accentColor": "#2a6bff",
                "secondaryColor": "#22d3ff",
            },
            "features": {
                "dashboards": True,
                "reports": True,
                "approvals": True,
                "invoices": True,
                "messaging": True,
            },
        },
        "createdAt": now,
    }
    if template.get("teamId"):
        doc["teamId"] = template["teamId"]
    else:
        sub = await db.sub_accounts.find_one({"_id": parse_object_id(sub_account_id)})
        if sub:
            doc["teamId"] = sub.get("teamId")

    new_id = str((await db.clients.insert_one(doc)).inserted_id)
    counts = await clone_client_setup(
        db,
        source_client_id=template_client_id,
        target_client_id=new_id,
        include_workflows=include_workflows,
        include_funnels=include_funnels,
        include_content=include_content,
    )

    from app.services.flow_orchestrator import emit_flow_event

    await emit_flow_event(
        db,
        event_type="client.onboarded",
        client_id=new_id,
        payload={"templateClientId": template_client_id, "cloneCounts": counts},
    )

    return new_id, counts
