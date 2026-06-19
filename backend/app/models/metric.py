from datetime import date as Date
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr

MetricSource = Literal["meta", "google", "ga4", "whatsapp", "manual"]


class MetricBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    date: Date
    source: MetricSource
    reach: int = 0
    impressions: int = 0
    clicks: int = 0
    leads: int = 0
    conversions: int = 0
    spend: float = 0.0
    revenue: float = 0.0


class MetricCreate(MetricBase):
    pass


class MetricUpdate(MongoModel):
    client_id: ObjectIdStr | None = Field(default=None, alias="clientId")
    date: Date | None = None
    source: MetricSource | None = None
    reach: int | None = None
    impressions: int | None = None
    clicks: int | None = None
    leads: int | None = None
    conversions: int | None = None
    spend: float | None = None
    revenue: float | None = None


class MetricRead(MetricBase):
    id: ObjectIdStr = Field(alias="_id")
