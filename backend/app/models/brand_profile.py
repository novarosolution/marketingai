"""Client knowledge base — brand profile for AI context."""

from __future__ import annotations

from pydantic import Field, field_validator

from app.models.common import MongoModel


class Offering(MongoModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    price_min: float | None = Field(default=None, alias="priceMin", ge=0)
    price_max: float | None = Field(default=None, alias="priceMax", ge=0)
    currency: str = Field(default="INR", max_length=8)

    @field_validator("price_max")
    @classmethod
    def max_gte_min(cls, v: float | None, info) -> float | None:
        if v is not None and info.data.get("price_min") is not None:
            if v < info.data["price_min"]:
                raise ValueError("priceMax must be >= priceMin")
        return v


class Persona(MongoModel):
    name: str = Field(default="", max_length=120)
    age_min: int | None = Field(default=None, alias="ageMin", ge=0, le=120)
    age_max: int | None = Field(default=None, alias="ageMax", ge=0, le=120)
    location: str = Field(default="", max_length=200)
    income: str = Field(default="", max_length=120)
    pain_points: list[str] = Field(default_factory=list, alias="painPoints")
    description: str = Field(default="", max_length=2000)


class BrandVoiceProfile(MongoModel):
    tone: str = Field(default="", max_length=80)
    do_say: list[str] = Field(default_factory=list, alias="doSay")
    dont_say: list[str] = Field(default_factory=list, alias="dontSay")


class MarketingGoals(MongoModel):
    goals: list[str] = Field(default_factory=list)
    monthly_budget_inr: float | None = Field(default=None, alias="monthlyBudgetInr", ge=0)
    priority_channels: list[str] = Field(default_factory=list, alias="priorityChannels")


class BrandProfile(MongoModel):
    legal_name: str = Field(default="", alias="legalName", max_length=200)
    brand_name: str = Field(default="", alias="brandName", max_length=200)
    city: str = Field(default="", max_length=120)
    website: str = Field(default="", max_length=500)
    languages: list[str] = Field(default_factory=list)

    one_liner: str = Field(default="", alias="oneLiner", max_length=300)
    description: str = Field(default="", max_length=5000)
    mission: str = Field(default="", max_length=2000)
    brand_story: str = Field(default="", alias="brandStory", max_length=5000)
    founding_year: int | None = Field(default=None, alias="foundingYear", ge=1800, le=2100)
    team_size: str = Field(default="", alias="teamSize", max_length=80)

    offerings: list[Offering] = Field(default_factory=list)
    personas: list[Persona] = Field(default_factory=list)
    usps: list[str] = Field(default_factory=list)
    competitors: list[str] = Field(default_factory=list)
    differentiator: str = Field(default="", max_length=2000)

    @field_validator("competitors")
    @classmethod
    def max_three_competitors(cls, v: list[str]) -> list[str]:
        if len(v) > 3:
            raise ValueError("At most 3 competitors allowed")
        return v

    voice: BrandVoiceProfile = Field(default_factory=BrandVoiceProfile)
    goals: MarketingGoals = Field(default_factory=MarketingGoals)

    primary_logo_asset_id: str | None = Field(default=None, alias="primaryLogoAssetId")
    featured_asset_ids: list[str] = Field(default_factory=list, alias="featuredAssetIds")


class BrandProfileUpdate(MongoModel):
    """Partial update — all fields optional."""

    legal_name: str | None = Field(default=None, alias="legalName", max_length=200)
    brand_name: str | None = Field(default=None, alias="brandName", max_length=200)
    city: str | None = Field(default=None, max_length=120)
    website: str | None = Field(default=None, max_length=500)
    languages: list[str] | None = None

    one_liner: str | None = Field(default=None, alias="oneLiner", max_length=300)
    description: str | None = None
    mission: str | None = None
    brand_story: str | None = Field(default=None, alias="brandStory")
    founding_year: int | None = Field(default=None, alias="foundingYear", ge=1800, le=2100)
    team_size: str | None = Field(default=None, alias="teamSize", max_length=80)

    offerings: list[Offering] | None = None
    personas: list[Persona] | None = None
    usps: list[str] | None = None
    competitors: list[str] | None = None
    differentiator: str | None = None

    voice: BrandVoiceProfile | None = None
    goals: MarketingGoals | None = None

    primary_logo_asset_id: str | None = Field(default=None, alias="primaryLogoAssetId")
    featured_asset_ids: list[str] | None = Field(default=None, alias="featuredAssetIds")
