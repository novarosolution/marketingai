from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

CampaignStatus = Literal["draft", "live", "optimizing", "ended"]


class CampaignKPIs(MongoModel):
    leads: int = 0
    orders: int = 0
    roas: float = 0.0
    conversion_rate: float = Field(default=0.0, alias="conversionRate")
    cpl: float = 0.0


class CampaignBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    channel: str
    objective: str = ""
    status: CampaignStatus = "draft"
    budget: float = 0.0
    spend: float = 0.0
    start_date: date | None = Field(default=None, alias="startDate")
    end_date: date | None = Field(default=None, alias="endDate")
    kpis: CampaignKPIs = Field(default_factory=CampaignKPIs)


class CampaignCreate(CampaignBase):
    pass


class CampaignUpdate(MongoModel):
    client_id: ObjectIdStr | None = Field(default=None, alias="clientId")
    name: str | None = None
    channel: str | None = None
    objective: str | None = None
    status: CampaignStatus | None = None
    budget: float | None = None
    spend: float | None = None
    start_date: date | None = Field(default=None, alias="startDate")
    end_date: date | None = Field(default=None, alias="endDate")
    kpis: CampaignKPIs | None = None


class CampaignRead(CampaignBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
