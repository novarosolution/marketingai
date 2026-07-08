"""Agency branding persistence and DNS helpers."""

from __future__ import annotations

from urllib.parse import urlparse

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.agency_branding import AgencyBranding, AgencyBrandingRead, AgencyBrandingUpdate
from app.utils.crud import parse_object_id


def default_product_name() -> str:
    return (getattr(settings, "product_name", None) or "").strip() or "Marketing Command Center"


def default_support_email() -> str:
    email = (getattr(settings, "support_email", None) or "").strip()
    if email:
        return email
    parsed = settings.email_from
    if "<" in parsed and ">" in parsed:
        return parsed.split("<")[1].split(">")[0].strip()
    if "@" in parsed:
        return parsed.strip()
    return ""


def default_agency_branding() -> AgencyBranding:
    from_name = ""
    parsed = settings.email_from
    if "<" in parsed:
        from_name = parsed.split("<")[0].strip().strip('"')
    return AgencyBranding(
        productName=default_product_name(),
        supportEmail=default_support_email(),
        emailFromName=from_name or default_product_name(),
        emailFromAddress="",
        primaryColor="#2a6bff",
        accentColor="#22d3ff",
        hideVendorBranding=True,
    )


async def get_team_agency_branding(db: AsyncIOMotorDatabase, team_id) -> AgencyBranding:
    team = await db.teams.find_one({"_id": parse_object_id(team_id)})
    raw = (team or {}).get("agencyBranding") or {}
    merged = default_agency_branding().model_dump(by_alias=True)
    merged.update(raw)
    return AgencyBranding.model_validate(merged)


def effective_email_from(branding: AgencyBranding) -> str:
    name = branding.email_from_name or branding.product_name or default_product_name()
    addr = (branding.email_from_address or "").strip()
    if not addr:
        parsed = settings.email_from
        if "<" in parsed and ">" in parsed:
            addr = parsed.split("<")[1].split(">")[0].strip()
        elif "@" in parsed:
            addr = parsed.strip()
        else:
            addr = "noreply@localhost"
    return f"{name} <{addr}>"


def portal_dns_records(custom_domain: str) -> list[dict[str, str]]:
    if not custom_domain:
        return []
    frontend = urlparse(settings.frontend_origin)
    target = frontend.netloc or frontend.path or "your-app.example.com"
    return [
        {
            "type": "CNAME",
            "name": custom_domain,
            "value": target,
            "purpose": "Portal & public pages on your domain",
        },
        {
            "type": "TXT",
            "name": f"_novaro-verify.{custom_domain}",
            "value": "novaro-portal-verify=1",
            "purpose": "Domain ownership verification (set portalCustomDomainVerified after adding)",
        },
    ]


def branding_to_read(branding: AgencyBranding) -> AgencyBrandingRead:
    return AgencyBrandingRead(
        productName=branding.product_name or default_product_name(),
        supportEmail=str(branding.support_email or default_support_email()),
        logoLightUrl=branding.logo_light_url,
        logoDarkUrl=branding.logo_dark_url,
        faviconUrl=branding.favicon_url,
        primaryColor=branding.primary_color,
        accentColor=branding.accent_color,
        emailFromName=branding.email_from_name or branding.product_name or default_product_name(),
        emailFromAddress=branding.email_from_address,
        portalCustomDomain=branding.portal_custom_domain,
        portalCustomDomainVerified=branding.portal_custom_domain_verified,
        hideVendorBranding=branding.hide_vendor_branding,
        emailFromEffective=effective_email_from(branding),
        dnsRecords=portal_dns_records(branding.portal_custom_domain),
    )


async def update_team_agency_branding(
    db: AsyncIOMotorDatabase,
    team_id,
    payload: AgencyBrandingUpdate,
) -> AgencyBrandingRead:
    current = await get_team_agency_branding(db, team_id)
    data = current.model_dump(by_alias=True)
    incoming = payload.model_dump(by_alias=True, exclude_unset=True)
    if incoming.get("portalCustomDomain") != data.get("portalCustomDomain"):
        incoming["portalCustomDomainVerified"] = False
    data.update(incoming)
    validated = AgencyBranding.model_validate(data)
    await db.teams.update_one(
        {"_id": parse_object_id(team_id)},
        {"$set": {"agencyBranding": validated.model_dump(by_alias=True)}},
    )
    return branding_to_read(validated)


async def find_team_by_portal_host(db: AsyncIOMotorDatabase, host: str):
    host = (host or "").split(":")[0].lower().strip(".")
    if not host:
        return None
    return await db.teams.find_one(
        {
            "agencyBranding.portalCustomDomain": host,
            "agencyBranding.portalCustomDomainVerified": True,
        }
    )
