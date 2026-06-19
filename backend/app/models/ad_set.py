from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now


class AdSetRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    ad_campaign_id: ObjectIdStr = Field(alias="adCampaignId")
    external_id: str = Field(alias="externalId")
    name: str
    status: Literal["active", "paused", "ended"] = "active"
    daily_budget: float = Field(default=0, alias="dailyBudget")
    spend: float = 0
    impressions: int = 0
    clicks: int = 0
    conversions: int = 0
    cpa: float = 0
    roas: float = 0
    targeting_summary: str = Field(default="", alias="targetingSummary")
    synced_at: datetime = Field(default_factory=utc_now, alias="syncedAt")
