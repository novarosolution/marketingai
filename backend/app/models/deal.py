from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

DealStatus = Literal["open", "won", "lost"]


class DealBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    contact_id: ObjectIdStr | None = Field(default=None, alias="contactId")
    title: str
    value: float = 0
    currency: str = "INR"
    stage: str
    pipeline_id: ObjectIdStr = Field(alias="pipelineId")
    probability: int = Field(default=10, ge=0, le=100)
    expected_close: date | None = Field(default=None, alias="expectedClose")
    status: DealStatus = "open"
    owner_id: ObjectIdStr | None = Field(default=None, alias="ownerId")


class DealCreate(DealBase):
    pass


class DealUpdate(MongoModel):
    contact_id: ObjectIdStr | None = Field(default=None, alias="contactId")
    title: str | None = None
    value: float | None = None
    currency: str | None = None
    stage: str | None = None
    pipeline_id: ObjectIdStr | None = Field(default=None, alias="pipelineId")
    probability: int | None = Field(default=None, ge=0, le=100)
    expected_close: date | None = Field(default=None, alias="expectedClose")
    status: DealStatus | None = None
    owner_id: ObjectIdStr | None = Field(default=None, alias="ownerId")


class DealRead(DealBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    contact_name: str | None = Field(default=None, alias="contactName")


class DealStats(MongoModel):
    client_id: str = Field(alias="clientId")
    pipeline_id: str | None = Field(default=None, alias="pipelineId")
    pipeline_value: float = Field(alias="pipelineValue")
    forecast: float
    win_rate: float = Field(alias="winRate")
    open_count: int = Field(alias="openCount")
    won_count: int = Field(alias="wonCount")
    lost_count: int = Field(alias="lostCount")
