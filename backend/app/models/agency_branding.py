"""Agency white-label branding stored on teams."""

from __future__ import annotations

import re

from pydantic import Field, field_validator

from app.models.common import MongoModel

_HEX_COLOR = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_DOMAIN = re.compile(
    r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$",
    re.IGNORECASE,
)


def validate_hex_color(value: str, *, field_name: str = "color") -> str:
    v = (value or "").strip()
    if not v:
        return v
    if not _HEX_COLOR.match(v):
        raise ValueError(f"{field_name} must be a hex color like #2a6bff")
    if len(v) == 4:
        v = f"#{v[1]}{v[1]}{v[2]}{v[2]}{v[3]}{v[3]}"
    return v.lower()


class AgencyBranding(MongoModel):
    product_name: str = Field(default="", alias="productName", max_length=80)
    support_email: str = Field(default="", alias="supportEmail")
    logo_light_url: str = Field(default="", alias="logoLightUrl")
    logo_dark_url: str = Field(default="", alias="logoDarkUrl")
    favicon_url: str = Field(default="", alias="faviconUrl")
    primary_color: str = Field(default="#2a6bff", alias="primaryColor")
    accent_color: str = Field(default="#22d3ff", alias="accentColor")
    email_from_name: str = Field(default="", alias="emailFromName", max_length=80)
    email_from_address: str = Field(default="", alias="emailFromAddress", max_length=120)
    portal_custom_domain: str = Field(default="", alias="portalCustomDomain")
    portal_custom_domain_verified: bool = Field(default=False, alias="portalCustomDomainVerified")
    hide_vendor_branding: bool = Field(default=True, alias="hideVendorBranding")

    @field_validator("primary_color", "accent_color")
    @classmethod
    def _colors(cls, v: str) -> str:
        if not v:
            return "#2a6bff"
        return validate_hex_color(v)

    @field_validator("portal_custom_domain")
    @classmethod
    def _domain(cls, v: str) -> str:
        return validate_domain(v)


class AgencyBrandingUpdate(MongoModel):
    product_name: str | None = Field(default=None, alias="productName", max_length=80)
    support_email: str | None = Field(default=None, alias="supportEmail")
    logo_light_url: str | None = Field(default=None, alias="logoLightUrl")
    logo_dark_url: str | None = Field(default=None, alias="logoDarkUrl")
    favicon_url: str | None = Field(default=None, alias="faviconUrl")
    primary_color: str | None = Field(default=None, alias="primaryColor")
    accent_color: str | None = Field(default=None, alias="accentColor")
    email_from_name: str | None = Field(default=None, alias="emailFromName", max_length=80)
    email_from_address: str | None = Field(default=None, alias="emailFromAddress", max_length=120)
    portal_custom_domain: str | None = Field(default=None, alias="portalCustomDomain")
    portal_custom_domain_verified: bool | None = Field(default=None, alias="portalCustomDomainVerified")
    hide_vendor_branding: bool | None = Field(default=None, alias="hideVendorBranding")

    @field_validator("primary_color", "accent_color")
    @classmethod
    def _colors(cls, v: str | None) -> str | None:
        if v is None or not str(v).strip():
            return v
        return validate_hex_color(str(v))

    @field_validator("portal_custom_domain")
    @classmethod
    def _domain_update(cls, v: str | None) -> str | None:
        if v is None or not str(v).strip():
            return v if v is None else ""
        return validate_domain(str(v))


def validate_domain(v: str) -> str:
    v = (v or "").strip().lower().rstrip(".")
    if not v:
        return ""
    if v.startswith("http://") or v.startswith("https://"):
        raise ValueError("Enter domain only, without http://")
    if not _DOMAIN.match(v):
        raise ValueError("Invalid domain format")
    return v


class AgencyBrandingRead(MongoModel):
    product_name: str = Field(alias="productName")
    support_email: str = Field(alias="supportEmail")
    logo_light_url: str = Field(alias="logoLightUrl")
    logo_dark_url: str = Field(alias="logoDarkUrl")
    favicon_url: str = Field(alias="faviconUrl")
    primary_color: str = Field(alias="primaryColor")
    accent_color: str = Field(alias="accentColor")
    email_from_name: str = Field(alias="emailFromName")
    email_from_address: str = Field(alias="emailFromAddress")
    portal_custom_domain: str = Field(alias="portalCustomDomain")
    portal_custom_domain_verified: bool = Field(alias="portalCustomDomainVerified")
    hide_vendor_branding: bool = Field(alias="hideVendorBranding")
    email_from_effective: str = Field(alias="emailFromEffective")
    dns_records: list[dict[str, str]] = Field(default_factory=list, alias="dnsRecords")


class PublicBrandingBundle(MongoModel):
    """Resolved branding for portal / public surfaces."""

    brand_name: str = Field(alias="brandName")
    product_name: str = Field(alias="productName")
    support_email: str = Field(alias="supportEmail")
    logo_url: str = Field(alias="logoUrl")
    logo_light_url: str = Field(alias="logoLightUrl")
    logo_dark_url: str = Field(alias="logoDarkUrl")
    favicon_url: str = Field(alias="faviconUrl")
    primary_color: str = Field(alias="primaryColor")
    accent_color: str = Field(alias="accentColor")
    secondary_color: str = Field(alias="secondaryColor")
    hide_vendor_branding: bool = Field(alias="hideVendorBranding")
    source: str = "agency"
