from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

AdEntityStatus = Literal["active", "paused", "ended", "draft"]


class AdCampaignRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    ad_account_id: ObjectIdStr = Field(alias="adAccountId")
    provider: Literal["meta", "google"]
    external_id: str = Field(alias="externalId")
    name: str
    objective: str = ""
    status: AdEntityStatus = "active"
    daily_budget: float = Field(default=0, alias="dailyBudget")
    lifetime_budget: float = Field(default=0, alias="lifetimeBudget")
    spend: float = 0
    impressions: int = 0
    clicks: int = 0
    conversions: int = 0
    revenue: float = 0
    roas: float = 0
    start_date: date | None = Field(default=None, alias="startDate")
    end_date: date | None = Field(default=None, alias="endDate")
    synced_at: datetime = Field(default_factory=utc_now, alias="syncedAt")


class AdBudgetUpdate(MongoModel):
    daily_budget: float | None = Field(default=None, alias="dailyBudget", ge=0)
    lifetime_budget: float | None = Field(default=None, alias="lifetimeBudget", ge=0)
    confirm: bool = False


class ConfirmAction(MongoModel):
    confirm: bool = False
