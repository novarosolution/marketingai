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
            return await _public_branding(db, doc)

    if slug:
        doc = await db.clients.find_one({"portalSettings.slug": slug, "portalSettings.enabled": True})
        if doc:
            return await _public_branding(db, doc)

    return None


async def _public_branding(db: AsyncIOMotorDatabase, client: dict) -> dict:
    from app.services.brand_resolver import resolve_client_branding

    ps = client.get("portalSettings") or default_portal_settings(client.get("name", ""))
    bundle = await resolve_client_branding(db, client_id=str(client["_id"]))
    return {
        "clientId": str(client["_id"]),
        "slug": ps.get("slug", ""),
        "brandName": bundle.brand_name,
        "productName": bundle.product_name,
        "supportEmail": bundle.support_email,
        "logoUrl": bundle.logo_url,
        "logoLightUrl": bundle.logo_light_url,
        "logoDarkUrl": bundle.logo_dark_url,
        "faviconUrl": bundle.favicon_url,
        "accentColor": bundle.primary_color,
        "secondaryColor": bundle.secondary_color,
        "primaryColor": bundle.primary_color,
        "hideVendorBranding": bundle.hide_vendor_branding,
        "features": ps.get("features") or default_portal_settings("")["features"],
    }
