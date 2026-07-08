"""Assemble full client knowledge base for AI prompts."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.brand_context import format_brand_context, get_brand_kit
from app.utils.crud import parse_object_id


async def get_client_doc(db: AsyncIOMotorDatabase, client_id: str) -> dict[str, Any]:
    doc = await db.clients.find_one({"_id": parse_object_id(client_id, "clientId")})
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client not found",
        )
    return doc


async def summarize_client_metrics(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    days: int = 30,
) -> str:
    since = (date.today() - timedelta(days=days)).isoformat()
    cursor = db.metrics.find(
        {"clientId": parse_object_id(client_id, "clientId"), "date": {"$gte": since}}
    ).sort("date", -1)

    metrics = await cursor.to_list(500)
    if not metrics:
        return "No recent metrics available for this client."

    totals = {
        "reach": 0,
        "impressions": 0,
        "clicks": 0,
        "leads": 0,
        "conversions": 0,
        "spend": 0.0,
        "revenue": 0.0,
    }
    by_source: dict[str, dict[str, float | int]] = {}

    for row in metrics:
        source = row.get("source", "unknown")
        bucket = by_source.setdefault(
            source,
            {"spend": 0.0, "revenue": 0.0, "leads": 0, "clicks": 0},
        )
        for key in totals:
            value = row.get(key, 0)
            if isinstance(value, (int, float)):
                totals[key] += value
        bucket["spend"] += float(row.get("spend", 0))
        bucket["revenue"] += float(row.get("revenue", 0))
        bucket["leads"] += int(row.get("leads", 0))
        bucket["clicks"] += int(row.get("clicks", 0))

    roas = totals["revenue"] / totals["spend"] if totals["spend"] else 0
    cpl = totals["spend"] / totals["leads"] if totals["leads"] else 0

    lines = [
        f"Metrics summary (last {days} days, {len(metrics)} daily rows):",
        f"- Spend: ₹{totals['spend']:,.0f} | Revenue: ₹{totals['revenue']:,.0f} | ROAS: {roas:.2f}x",
        f"- Leads: {totals['leads']} | Conversions: {totals['conversions']} | CPL: ₹{cpl:,.0f}",
        f"- Reach: {totals['reach']:,} | Clicks: {totals['clicks']:,}",
        "By source:",
    ]
    for source, stats in sorted(by_source.items()):
        src_roas = stats["revenue"] / stats["spend"] if stats["spend"] else 0
        lines.append(
            f"  • {source}: spend ₹{stats['spend']:,.0f}, "
            f"leads {stats['leads']}, ROAS {src_roas:.2f}x"
        )
    return "\n".join(lines)


async def get_default_user_id(db: AsyncIOMotorDatabase) -> ObjectId:
    user = await db.users.find_one({}, sort=[("createdAt", 1)])
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No users in database — run seed first",
        )
    return user["_id"]


def _join_lines(parts: list[str]) -> str:
    return "\n".join(p for p in parts if p and p.strip())


def _format_list(label: str, items: list[str]) -> str:
    if not items:
        return ""
    return f"{label}: " + "; ".join(items)


def format_brand_profile(profile: dict[str, Any], client: dict[str, Any]) -> str:
    """Format structured brand profile from client.brandProfile."""
    if not profile and not client.get("brandNotes"):
        return ""

    lines: list[str] = ["## Brand profile"]
    legal = profile.get("legalName") or client.get("name", "")
    brand = profile.get("brandName") or client.get("name", "")
    lines.append(f"Legal name: {legal}")
    lines.append(f"Brand name: {brand}")
    lines.append(f"Industry: {client.get('industry', '')}")
    if profile.get("city"):
        lines.append(f"City: {profile['city']}")
    if profile.get("website"):
        lines.append(f"Website: {profile['website']}")
    if profile.get("languages"):
        lines.append(_format_list("Languages", profile["languages"]))

    contact = client.get("contact") or {}
    if contact.get("email"):
        lines.append(f"Contact email: {contact['email']}")
    if contact.get("phone"):
        lines.append(f"Phone: {contact['phone']}")
    if contact.get("whatsapp"):
        lines.append(f"WhatsApp: {contact['whatsapp']}")

    if profile.get("oneLiner"):
        lines.append(f"One-liner: {profile['oneLiner']}")
    if profile.get("description"):
        lines.append(f"About: {profile['description']}")
    if profile.get("mission"):
        lines.append(f"Mission: {profile['mission']}")
    if profile.get("brandStory"):
        lines.append(f"Brand story: {profile['brandStory']}")
    if profile.get("foundingYear"):
        lines.append(f"Founded: {profile['foundingYear']}")
    if profile.get("teamSize"):
        lines.append(f"Team size: {profile['teamSize']}")
    if client.get("brandNotes"):
        lines.append(f"Internal notes: {client['brandNotes']}")

    offerings = profile.get("offerings") or []
    if offerings:
        lines.append("Offerings:")
        for o in offerings[:12]:
            price = ""
            if o.get("priceMin") is not None or o.get("priceMax") is not None:
                lo = o.get("priceMin", "")
                hi = o.get("priceMax", "")
                price = f" (₹{lo}–₹{hi})" if lo != hi else f" (₹{lo})"
            desc = f" — {o['description']}" if o.get("description") else ""
            lines.append(f"  • {o.get('name', 'Offering')}{price}{desc}")

    personas = profile.get("personas") or []
    if personas:
        lines.append("Target personas:")
        for p in personas[:6]:
            age = ""
            if p.get("ageMin") is not None or p.get("ageMax") is not None:
                age = f", age {p.get('ageMin', '?')}–{p.get('ageMax', '?')}"
            loc = f", {p['location']}" if p.get("location") else ""
            inc = f", income {p['income']}" if p.get("income") else ""
            pains = p.get("painPoints") or []
            pain_str = f" — pains: {', '.join(pains)}" if pains else ""
            lines.append(
                f"  • {p.get('name') or 'Persona'}{age}{loc}{inc}{pain_str}"
            )
            if p.get("description"):
                lines.append(f"    {p['description']}")

    if profile.get("usps"):
        lines.append(_format_list("USPs", profile["usps"]))
    if profile.get("competitors"):
        lines.append(_format_list("Top competitors", profile["competitors"]))
    if profile.get("differentiator"):
        lines.append(f"Differentiator: {profile['differentiator']}")

    voice = profile.get("voice") or {}
    if voice.get("tone"):
        lines.append(f"Brand tone: {voice['tone']}")
    if voice.get("doSay"):
        lines.append(_format_list("Do say", voice["doSay"]))
    if voice.get("dontSay"):
        lines.append(_format_list("Don't say", voice["dontSay"]))

    goals = profile.get("goals") or {}
    if goals.get("goals"):
        lines.append(_format_list("Marketing goals", goals["goals"]))
    if goals.get("monthlyBudgetInr"):
        lines.append(f"Monthly marketing budget: ₹{goals['monthlyBudgetInr']:,.0f}")
    if goals.get("priorityChannels"):
        lines.append(_format_list("Priority channels", goals["priorityChannels"]))

    return _join_lines(lines)


def format_asset_library_context(assets: list[dict[str, Any]]) -> str:
    if not assets:
        return ""
    lines = ["## Visual asset library"]
    for a in assets[:20]:
        tags = ", ".join(a.get("tags") or []) or "untagged"
        folder = a.get("folder", "general")
        desc = a.get("visionDescription") or ""
        line = f"- {a.get('name', 'asset')} [{folder}, {tags}]"
        if desc:
            line += f"\n  Vision: {desc[:400]}"
        lines.append(line)
    return _join_lines(lines)


async def summarize_recent_activity(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    limit: int = 8,
) -> str:
    cid = parse_object_id(client_id)
    activities = (
        await db.activities.find({"clientId": cid})
        .sort("at", -1)
        .limit(limit)
        .to_list(limit)
    )
    if not activities:
        return ""

    lines = ["## Recent activity"]
    for act in activities:
        at = act.get("at")
        ts = at.strftime("%Y-%m-%d") if hasattr(at, "strftime") else str(at)
        lines.append(f"- [{ts}] {act.get('type', 'activity')}: {act.get('title', act.get('body', ''))[:120]}")
    return _join_lines(lines)


async def get_client_context(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    include_metrics: bool = True,
    include_activity: bool = True,
    include_assets: bool = True,
    metrics_days: int = 30,
) -> str:
    """Single entry point — brand profile + kit + assets + metrics + activity."""
    client = await get_client_doc(db, client_id)
    profile = client.get("brandProfile") or {}

    sections: list[str] = [
        format_brand_profile(profile, client),
    ]

    kit = await get_brand_kit(db, client_id)
    brand_ctx = format_brand_context(kit)
    if brand_ctx:
        sections.append(f"## Visual identity\n{brand_ctx}")
        if kit:
            logos = kit.get("logos") or []
            if logos:
                sections.append(
                    "Logos: "
                    + ", ".join(f"{lg.get('label', 'logo')}: {lg.get('url', '')}" for lg in logos[:4])
                )

    if include_assets:
        asset_query: dict[str, Any] = {"clientId": parse_object_id(client_id)}
        assets = await db.assets.find(asset_query).sort("createdAt", -1).limit(25).to_list(25)
        asset_ctx = format_asset_library_context(assets)
        if asset_ctx:
            sections.append(asset_ctx)

    if include_metrics:
        sections.append(await summarize_client_metrics(db, client_id, days=metrics_days))

    if include_activity:
        activity_ctx = await summarize_recent_activity(db, client_id)
        if activity_ctx:
            sections.append(activity_ctx)

    return "\n\n".join(s for s in sections if s.strip())


def format_client_context(client: dict[str, Any]) -> str:
    """Compact legacy formatter — prefer get_client_context() for AI."""
    profile = client.get("brandProfile") or {}
    contact = client.get("contact", {})
    brand = profile.get("brandName") or client.get("name", "")
    one_liner = profile.get("oneLiner") or client.get("brandNotes", "")
    return (
        f"Client: {brand} ({client.get('type')}, {client.get('industry')})\n"
        f"Status: {client.get('status')}\n"
        f"Pitch: {one_liner}\n"
        f"Contact: {contact.get('email', '')}, WhatsApp {contact.get('whatsapp', '')}"
    )
