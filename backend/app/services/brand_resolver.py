"""Unified brand resolution — agency defaults with per-client overrides."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.agency_branding import PublicBrandingBundle
from app.services.agency_branding_service import (
    default_product_name,
    default_support_email,
    find_team_by_portal_host,
    get_team_agency_branding,
)
from app.services.portal_branding import default_portal_settings
from app.utils.crud import get_doc_or_404, parse_object_id


async def _logo_from_asset(db: AsyncIOMotorDatabase, asset_id: str | None) -> str:
    if not asset_id:
        return ""
    try:
        doc = await db.assets.find_one({"_id": parse_object_id(asset_id)})
    except Exception:
        return ""
    return (doc or {}).get("url") or ""


def _agency_bundle(agency, *, source: str = "agency") -> PublicBrandingBundle:
    logo = agency.logo_dark_url or agency.logo_light_url
    return PublicBrandingBundle(
        brandName=agency.product_name or default_product_name(),
        productName=agency.product_name or default_product_name(),
        supportEmail=str(agency.support_email or default_support_email()),
        logoUrl=logo,
        logoLightUrl=agency.logo_light_url,
        logoDarkUrl=agency.logo_dark_url or agency.logo_light_url,
        faviconUrl=agency.favicon_url,
        primaryColor=agency.primary_color,
        accentColor=agency.accent_color,
        secondaryColor=agency.accent_color,
        hideVendorBranding=agency.hide_vendor_branding,
        source=source,
    )


async def resolve_agency_branding(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
) -> PublicBrandingBundle:
    agency = await get_team_agency_branding(db, team_id)
    return _agency_bundle(agency)


async def resolve_agency_branding_by_host(
    db: AsyncIOMotorDatabase,
    *,
    host: str = "",
) -> PublicBrandingBundle | None:
    team = await find_team_by_portal_host(db, host)
    if team:
        agency = await get_team_agency_branding(db, team["_id"])
        return _agency_bundle(agency)
    # Single-tenant dev fallback: first team
    team = await db.teams.find_one({})
    if team:
        agency = await get_team_agency_branding(db, team["_id"])
        return _agency_bundle(agency)
    return None


async def resolve_client_branding(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
) -> PublicBrandingBundle:
    client = await get_doc_or_404(db.clients, client_id)
    team_id = client.get("teamId")
    agency = await get_team_agency_branding(db, team_id) if team_id else None
    agency_base = _agency_bundle(agency) if agency else PublicBrandingBundle(
        brandName=default_product_name(),
        productName=default_product_name(),
        supportEmail=default_support_email(),
        logoUrl="",
        logoLightUrl="",
        logoDarkUrl="",
        faviconUrl="",
        primaryColor="#2a6bff",
        accentColor="#22d3ff",
        secondaryColor="#22d3ff",
        hideVendorBranding=True,
        source="agency",
    )

    ps = client.get("portalSettings") or default_portal_settings(client.get("name", ""))
    pb = ps.get("branding") or {}
    profile = client.get("brandProfile") or {}

    client_logo = pb.get("logoUrl") or ""
    if not client_logo:
        client_logo = await _logo_from_asset(db, profile.get("primaryLogoAssetId"))

    brand_name = pb.get("brandName") or profile.get("brandName") or client.get("name") or agency_base.brand_name
    accent = pb.get("accentColor") or agency_base.primary_color
    secondary = pb.get("secondaryColor") or agency_base.accent_color

    if not any([pb.get("brandName"), pb.get("logoUrl"), pb.get("accentColor"), profile.get("primaryLogoAssetId")]):
        return PublicBrandingBundle(
            brandName=brand_name,
            productName=agency_base.product_name,
            supportEmail=agency_base.support_email,
            logoUrl=agency_base.logo_url,
            logoLightUrl=agency_base.logo_light_url,
            logoDarkUrl=agency_base.logo_dark_url,
            faviconUrl=agency_base.favicon_url,
            primaryColor=agency_base.primary_color,
            accentColor=agency_base.accent_color,
            secondaryColor=agency_base.secondary_color,
            hideVendorBranding=agency_base.hide_vendor_branding,
            source="agency",
        )

    return PublicBrandingBundle(
        brandName=brand_name,
        productName=agency_base.product_name,
        supportEmail=agency_base.support_email,
        logoUrl=client_logo or agency_base.logo_url,
        logoLightUrl=client_logo or agency_base.logo_light_url,
        logoDarkUrl=client_logo or agency_base.logo_dark_url,
        faviconUrl=agency_base.favicon_url,
        primaryColor=accent,
        accentColor=secondary,
        secondaryColor=secondary,
        hideVendorBranding=agency_base.hide_vendor_branding,
        source="client",
    )


async def resolve_client_by_slug(db: AsyncIOMotorDatabase, slug: str) -> dict | None:
    return await db.clients.find_one({"portalSettings.slug": slug.lower(), "portalSettings.enabled": True})


async def resolve_public_branding_by_slug(
    db: AsyncIOMotorDatabase,
    *,
    slug: str,
) -> PublicBrandingBundle | None:
    doc = await resolve_client_by_slug(db, slug)
    if not doc:
        return None
    bundle = await resolve_client_branding(db, client_id=str(doc["_id"]))
    return bundle


def branding_for_pdf(bundle: PublicBrandingBundle) -> dict:
    return {
        "brandName": bundle.brand_name,
        "logoUrl": bundle.logo_url,
        "accentColor": bundle.primary_color,
        "productName": bundle.product_name,
        "supportEmail": bundle.support_email,
    }


def email_footer_html(bundle: PublicBrandingBundle) -> str:
    product = bundle.product_name or default_product_name()
    support = bundle.support_email or default_support_email()
    support_line = (
        f'Questions? <a href="mailto:{support}" style="color:#64748b;">{support}</a>'
        if support
        else ""
    )
    return (
        f'<div style="padding:16px 24px;font-size:11px;color:#94a3b8;text-align:center;border-top:1px solid #e2e8f0;">'
        f"Sent via {product}. {support_line}"
        f"</div>"
    )
