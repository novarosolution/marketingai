from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

AttributionModel = Literal["first", "last", "linear"]


class AttributionTouchRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    contact_id: ObjectIdStr | None = Field(default=None, alias="contactId")
    session_id: str = Field(default="", alias="sessionId")
    channel: str = ""
    source: str = ""
    medium: str = ""
    campaign: str = ""
    touch_type: str = Field(default="click", alias="touchType")
    at: datetime = Field(default_factory=utc_now)


class AttributionCredit(MongoModel):
    channel: str
    source: str
    credit: float
    conversions: float = 0
    revenue: float = 0


class AttributionResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    model: AttributionModel
    range: str
    credits: list[AttributionCredit]
    total_conversions: int = Field(alias="totalConversions")
    total_revenue: float = Field(alias="totalRevenue")
