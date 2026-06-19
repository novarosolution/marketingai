"""Resolve portal branding by slug or custom domain."""

from __future__ import annotations

import re

from motor.motor_asyncio import AsyncIOMotorDatabase


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]


def default_portal_settings(client_name: str) -> dict:
    return {
        "enabled": True,
        "slug": _slugify(client_name),
        "customDomain": "",
        "customDomainVerified": False,
        "branding": {
            "brandName": client_name,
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
    }


async def get_client_portal_settings(db: AsyncIOMotorDatabase, client_id: str) -> dict:
    from app.utils.crud import get_doc_or_404

    client = await get_doc_or_404(db.clients, client_id)
    settings = client.get("portalSettings")
    if not settings:
        settings = default_portal_settings(client.get("name", "Client"))
    return settings


async def resolve_portal_branding(
    db: AsyncIOMotorDatabase,
    *,
    slug: str = "",
    host: str = "",
) -> dict | None:
    host = (host or "").split(":")[0].lower().strip(".")
    slug = slug.lower().strip()

    if host:
        doc = await db.clients.find_one(
            {
                "portalSettings.customDomain": host,
                "portalSettings.customDomainVerified": True,
                "portalSettings.enabled": True,
            }
        )
        if doc:
            return _public_branding(doc)

    if slug:
        doc = await db.clients.find_one({"portalSettings.slug": slug, "portalSettings.enabled": True})
        if doc:
            return _public_branding(doc)

    return None


def _public_branding(client: dict) -> dict:
    ps = client.get("portalSettings") or default_portal_settings(client.get("name", ""))
    branding = ps.get("branding") or {}
    return {
        "clientId": str(client["_id"]),
        "slug": ps.get("slug", ""),
        "brandName": branding.get("brandName") or client.get("name", ""),
        "logoUrl": branding.get("logoUrl", ""),
        "accentColor": branding.get("accentColor", "#2a6bff"),
        "secondaryColor": branding.get("secondaryColor", "#22d3ff"),
        "features": ps.get("features") or default_portal_settings("")["features"],
    }
