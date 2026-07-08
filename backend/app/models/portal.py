from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

PortalFeature = Literal["dashboards", "reports", "approvals", "invoices", "messaging"]


class PortalBranding(MongoModel):
    brand_name: str = Field(default="", alias="brandName")
    logo_url: str = Field(default="", alias="logoUrl")
    accent_color: str = Field(default="#2a6bff", alias="accentColor")
    secondary_color: str = Field(default="#22d3ff", alias="secondaryColor")


class PortalFeatures(MongoModel):
    dashboards: bool = True
    reports: bool = True
    approvals: bool = True
    invoices: bool = True
    messaging: bool = True


class PortalSettings(MongoModel):
    enabled: bool = True
    slug: str = ""
    custom_domain: str = Field(default="", alias="customDomain")
    custom_domain_verified: bool = Field(default=False, alias="customDomainVerified")
    branding: PortalBranding = Field(default_factory=PortalBranding)
    features: PortalFeatures = Field(default_factory=PortalFeatures)


class PortalSettingsUpdate(MongoModel):
    enabled: bool | None = None
    slug: str | None = None
    custom_domain: str | None = Field(default=None, alias="customDomain")
    custom_domain_verified: bool | None = Field(default=None, alias="customDomainVerified")
    branding: PortalBranding | None = None
    features: PortalFeatures | None = None


class ClientUserRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    name: str
    email: EmailStr
    client_id: ObjectIdStr = Field(alias="clientId")
    status: Literal["active", "disabled"] = "active"
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class ClientUserCreate(MongoModel):
    name: str = Field(min_length=2)
    email: EmailStr
    password: str = Field(min_length=8)
    client_id: str = Field(alias="clientId")


class PortalUserInvite(MongoModel):
    """Invite a client portal user (agency-side onboarding)."""

    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class PortalBrandingPublic(MongoModel):
    client_id: str = Field(alias="clientId")
    slug: str = ""
    brand_name: str = Field(alias="brandName")
    logo_url: str = Field(alias="logoUrl")
    accent_color: str = Field(alias="accentColor")
    secondary_color: str = Field(alias="secondaryColor")
    features: PortalFeatures = Field(default_factory=PortalFeatures)


class PortalMessageRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    sender_type: Literal["client", "agency"] = Field(alias="senderType")
    sender_name: str = Field(alias="senderName")
    body: str
    created_at: datetime = Field(alias="createdAt")


class PortalMessageCreate(MongoModel):
    body: str = Field(min_length=1, max_length=4000)
