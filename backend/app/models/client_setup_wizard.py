"""Client setup wizard — multi-step onboarding state and payloads."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field

from app.models.brand_profile import BrandProfileUpdate, BrandVoiceProfile, MarketingGoals, Offering, Persona
from app.models.client import ClientType, Contact
from app.models.common import MongoModel, ObjectIdStr, utc_now

SetupWizardStep = Literal[
    "basics",
    "about",
    "offerings",
    "audience",
    "voice",
    "visuals",
    "goals",
    "connect",
    "portal",
    "review",
]

SETUP_WIZARD_STEPS: tuple[SetupWizardStep, ...] = (
    "basics",
    "about",
    "offerings",
    "audience",
    "voice",
    "visuals",
    "goals",
    "connect",
    "portal",
    "review",
)

SetupWizardMode = Literal["new", "rerun"]


class SetupWizardMeta(MongoModel):
    """Persisted on the client document under setupWizard."""

    current_step: SetupWizardStep = Field(default="basics", alias="currentStep")
    completed_steps: list[SetupWizardStep] = Field(default_factory=list, alias="completedSteps")
    mode: SetupWizardMode = "new"
    connect_skipped: bool = Field(default=False, alias="connectSkipped")
    portal_skipped: bool = Field(default=False, alias="portalSkipped")
    started_at: datetime = Field(default_factory=utc_now, alias="startedAt")
    last_saved_at: datetime | None = Field(default=None, alias="lastSavedAt")
    completed_at: datetime | None = Field(default=None, alias="completedAt")


class SetupWizardBasics(MongoModel):
    name: str = Field(min_length=1, max_length=200)
    industry: str = Field(min_length=1, max_length=120)
    type: ClientType = "service"
    contact: Contact
    brand_name: str = Field(default="", alias="brandName")
    city: str = ""
    website: str = ""
    languages: list[str] = Field(default_factory=lambda: ["English", "Hindi"])


class SetupWizardCreateRequest(MongoModel):
    """Step 1 — creates client in onboarding status."""

    sub_account_id: str = Field(alias="subAccountId")
    basics: SetupWizardBasics


class SetupWizardRerunRequest(MongoModel):
    pass


class SetupWizardStepSaveRequest(MongoModel):
    step: SetupWizardStep
    basics: SetupWizardBasics | None = None
    brand_profile: BrandProfileUpdate | None = Field(default=None, alias="brandProfile")
    brand_notes: str | None = Field(default=None, alias="brandNotes")
    connect_skipped: bool | None = Field(default=None, alias="connectSkipped")
    portal_skipped: bool | None = Field(default=None, alias="portalSkipped")
    portal_user: PortalWizardInvite | None = Field(default=None, alias="portalUser")


class PortalWizardInvite(MongoModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal["viewer", "approver"] = "approver"


class WebsiteSuggestRequest(MongoModel):
    website_url: str = Field(alias="websiteUrl", min_length=4, max_length=500)


class WebsiteSuggestResponse(MongoModel):
    """AI suggestions — not saved until user confirms via step save."""

    suggestion_id: str = Field(alias="suggestionId")
    one_liner: str = Field(default="", alias="oneLiner")
    description: str = ""
    mission: str = ""
    offerings: list[Offering] = Field(default_factory=list)
    personas: list[Persona] = Field(default_factory=list)
    usps: list[str] = Field(default_factory=list)
    competitors: list[str] = Field(default_factory=list)
    differentiator: str = ""
    voice: BrandVoiceProfile = Field(default_factory=BrandVoiceProfile)
    goals: MarketingGoals = Field(default_factory=MarketingGoals)
    source_excerpt: str = Field(default="", alias="sourceExcerpt")


class PaletteExtractRequest(MongoModel):
    asset_id: str = Field(alias="assetId")


class PaletteExtractResponse(MongoModel):
    colors: list[dict[str, str]]  # {name, hex}


class SetupWizardSummary(MongoModel):
    client_id: str = Field(alias="clientId")
    name: str
    brand_name: str = Field(alias="brandName")
    industry: str
    city: str = ""
    website: str = ""
    offerings_count: int = Field(default=0, alias="offeringsCount")
    personas_count: int = Field(default=0, alias="personasCount")
    tone: str = ""
    goals: list[str] = Field(default_factory=list)
    priority_channels: list[str] = Field(default_factory=list, alias="priorityChannels")
    logo_asset_id: str | None = Field(default=None, alias="logoAssetId")
    portal_invited: bool = Field(default=False, alias="portalInvited")


class SetupWizardRead(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    setup_wizard: SetupWizardMeta = Field(alias="setupWizard")
    basics: SetupWizardBasics | None = None
    brand_profile: dict = Field(default_factory=dict, alias="brandProfile")
    brand_notes: str = Field(default="", alias="brandNotes")
    summary: SetupWizardSummary | None = None


class SetupWizardFinishResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    status: str
    content_items_seeded: int = Field(alias="contentItemsSeeded")
    briefing_id: str | None = Field(default=None, alias="briefingId")
    dashboard_created: bool = Field(default=False, alias="dashboardCreated")


class SetupWizardInProgressItem(MongoModel):
    client_id: str = Field(alias="clientId")
    name: str
    current_step: SetupWizardStep = Field(alias="currentStep")
    last_saved_at: datetime | None = Field(default=None, alias="lastSavedAt")
