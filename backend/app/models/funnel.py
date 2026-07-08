from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

FunnelStepType = Literal["page", "form", "email", "wait", "condition"]


class FunnelStep(MongoModel):
    id: str
    type: FunnelStepType
    ref: str = ""
    label: str = ""


class FunnelBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    steps: list[FunnelStep] = Field(default_factory=list)


class FunnelCreate(FunnelBase):
    pass


class FunnelUpdate(MongoModel):
    name: str | None = None
    steps: list[FunnelStep] | None = None


class FunnelRead(FunnelBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class FunnelStepStats(MongoModel):
    index: int
    type: FunnelStepType
    ref: str
    label: str
    entered: int = 0
    completed: int = 0
    conversion_from_previous: float | None = Field(
        default=None, alias="conversionFromPrevious"
    )
    conversion_from_start: float = Field(default=0, alias="conversionFromStart")


class FunnelStats(MongoModel):
    funnel_id: str = Field(alias="funnelId")
    client_id: str = Field(alias="clientId")
    name: str
    steps: list[FunnelStepStats]
    overall_conversion: float = Field(alias="overallConversion")


class FunnelEventPayload(MongoModel):
    funnel_id: str = Field(alias="funnelId")
    step_index: int = Field(alias="stepIndex", ge=0)
    session_id: str = Field(alias="sessionId")
    event: Literal["view", "complete"] = "view"
    contact_id: str | None = Field(default=None, alias="contactId")
