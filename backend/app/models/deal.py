from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator

from app.models.common import MongoModel, ObjectIdStr, utc_now

DealStatus = Literal["open", "won", "lost"]

LOST_REASONS = (
    "price",
    "competitor",
    "timing",
    "no_budget",
    "no_response",
    "scope_mismatch",
    "other",
)


class DealBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    contact_id: ObjectIdStr | None = Field(default=None, alias="contactId")
    title: str = Field(min_length=1, max_length=200)
    value: float = Field(default=0, ge=0)
    currency: str = "INR"
    stage: str
    pipeline_id: ObjectIdStr = Field(alias="pipelineId")
    probability: int = Field(default=10, ge=0, le=100)
    expected_close: date | None = Field(default=None, alias="expectedClose")
    status: DealStatus = "open"
    owner_id: ObjectIdStr | None = Field(default=None, alias="ownerId")
    lost_reason: str | None = Field(default=None, alias="lostReason")
    invoice_id: ObjectIdStr | None = Field(default=None, alias="invoiceId")

    @field_validator("expected_close", mode="before")
    @classmethod
    def _coerce_expected_close(cls, v: date | datetime | None) -> date | None:
        if isinstance(v, datetime):
            return v.date()
        return v


class DealCreate(DealBase):
    pass


class DealUpdate(MongoModel):
    contact_id: ObjectIdStr | None = Field(default=None, alias="contactId")
    title: str | None = Field(default=None, min_length=1, max_length=200)
    value: float | None = Field(default=None, ge=0)
    currency: str | None = None
    stage: str | None = None
    pipeline_id: ObjectIdStr | None = Field(default=None, alias="pipelineId")
    probability: int | None = Field(default=None, ge=0, le=100)
    expected_close: date | None = Field(default=None, alias="expectedClose")
    status: DealStatus | None = None
    owner_id: ObjectIdStr | None = Field(default=None, alias="ownerId")
    lost_reason: str | None = Field(default=None, alias="lostReason")

    @field_validator("lost_reason")
    @classmethod
    def _strip_lost_reason(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        return s or None


class DealRead(DealBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    stage_changed_at: datetime | None = Field(default=None, alias="stageChangedAt")
    won_at: datetime | None = Field(default=None, alias="wonAt")
    lost_at: datetime | None = Field(default=None, alias="lostAt")
    contact_name: str | None = Field(default=None, alias="contactName")
    days_stale: int | None = Field(default=None, alias="daysStale")
    is_rotting: bool = Field(default=False, alias="isRotting")


class DealStats(MongoModel):
    client_id: str = Field(alias="clientId")
    pipeline_id: str | None = Field(default=None, alias="pipelineId")
    pipeline_value: float = Field(alias="pipelineValue")
    forecast: float
    weighted_forecast: float = Field(alias="weightedForecast")
    win_rate: float = Field(alias="winRate")
    open_count: int = Field(alias="openCount")
    won_count: int = Field(alias="wonCount")
    lost_count: int = Field(alias="lostCount")
    rotting_count: int = Field(alias="rottingCount", default=0)


class RottingDeal(MongoModel):
    deal_id: str = Field(alias="dealId")
    title: str
    stage: str
    value: float
    days_stale: int = Field(alias="daysStale")
    reason: Literal["stage_stale", "overdue_close"]


class DealInvoiceHandoff(MongoModel):
    invoice_id: str = Field(alias="invoiceId")
    invoice_number: str = Field(alias="invoiceNumber")
    amount: float
    deal_id: str = Field(alias="dealId")
