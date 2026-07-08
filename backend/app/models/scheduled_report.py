from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.analytics import RangeKey
from app.models.common import MongoModel, ObjectIdStr, utc_now

ReportFrequency = Literal["weekly", "monthly"]


class WhiteLabelConfig(MongoModel):
    brand_name: str = Field(default="Novaro AI", alias="brandName")
    logo_url: str = Field(default="", alias="logoUrl")
    accent_color: str = Field(default="#2a6bff", alias="accentColor")


class ScheduledReportBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str = "Monthly Performance Report"
    frequency: ReportFrequency = "monthly"
    day_of_week: int = Field(default=1, alias="dayOfWeek", ge=0, le=6)
    day_of_month: int = Field(default=1, alias="dayOfMonth", ge=1, le=28)
    recipients: list[str] = Field(default_factory=list)
    range: RangeKey = "30d"
    enabled: bool = True
    white_label: WhiteLabelConfig = Field(default_factory=WhiteLabelConfig, alias="whiteLabel")


class ScheduledReportCreate(ScheduledReportBase):
    pass


class ScheduledReportUpdate(MongoModel):
    name: str | None = None
    frequency: ReportFrequency | None = None
    day_of_week: int | None = Field(default=None, alias="dayOfWeek")
    day_of_month: int | None = Field(default=None, alias="dayOfMonth")
    recipients: list[str] | None = None
    range: RangeKey | None = None
    enabled: bool | None = None
    white_label: WhiteLabelConfig | None = Field(default=None, alias="whiteLabel")


class ScheduledReportRead(ScheduledReportBase):
    id: ObjectIdStr = Field(alias="_id")
    last_sent_at: datetime | None = Field(default=None, alias="lastSentAt")
    next_run_at: datetime | None = Field(default=None, alias="nextRunAt")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class ReportShareCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    range: RangeKey = "30d"
    expires_days: int = Field(default=30, alias="expiresDays", ge=1, le=365)
    white_label: WhiteLabelConfig = Field(default_factory=WhiteLabelConfig, alias="whiteLabel")


class ReportShareRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    token: str
    range: RangeKey
    url: str = ""
    expires_at: datetime = Field(alias="expiresAt")
    view_count: int = Field(default=0, alias="viewCount")
    white_label: WhiteLabelConfig = Field(default_factory=WhiteLabelConfig, alias="whiteLabel")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
