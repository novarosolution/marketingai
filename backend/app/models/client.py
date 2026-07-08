from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field

from app.models.common import MongoModel, ObjectIdStr, utc_now
from app.models.brand_profile import BrandProfile, BrandProfileUpdate
from app.models.portal import PortalSettingsUpdate

ClientType = Literal["service", "product"]
ClientStatus = Literal["active", "onboarding", "paused"]


class Contact(MongoModel):
    email: EmailStr
    phone: str = ""
    whatsapp: str = ""


class ClientBase(MongoModel):
    name: str
    industry: str
    type: ClientType
    status: ClientStatus = "active"
    contact: Contact
    brand_notes: str = Field(default="", alias="brandNotes")
    brand_profile: BrandProfile = Field(default_factory=BrandProfile, alias="brandProfile")
    sub_account_id: str | None = Field(default=None, alias="subAccountId")
    team_id: str | None = Field(default=None, alias="teamId")


class ClientCreate(ClientBase):
    sub_account_id: str = Field(alias="subAccountId")


class ClientUpdate(MongoModel):
    name: str | None = None
    industry: str | None = None
    type: ClientType | None = None
    status: ClientStatus | None = None
    contact: Contact | None = None
    brand_notes: str | None = Field(default=None, alias="brandNotes")
    brand_profile: BrandProfileUpdate | None = Field(default=None, alias="brandProfile")
    portal_settings: PortalSettingsUpdate | None = Field(default=None, alias="portalSettings")


class ClientRead(ClientBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    portal_settings: dict | None = Field(default=None, alias="portalSettings")
    cloned_from_id: str | None = Field(default=None, alias="clonedFromId")
