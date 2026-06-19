from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

StrategyStatus = Literal["active", "archived"]


class StrategyBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    version: int = 1
    goal: str
    plan_markdown: str = Field(alias="planMarkdown")
    channels: list[str] = Field(default_factory=list)
    kpis: list[str] = Field(default_factory=list)
    status: StrategyStatus = "active"
    created_by: ObjectIdStr = Field(alias="createdBy")


class StrategyCreate(StrategyBase):
    pass


class StrategyUpdate(MongoModel):
    client_id: ObjectIdStr | None = Field(default=None, alias="clientId")
    version: int | None = None
    goal: str | None = None
    plan_markdown: str | None = Field(default=None, alias="planMarkdown")
    channels: list[str] | None = None
    kpis: list[str] | None = None
    status: StrategyStatus | None = None
    created_by: ObjectIdStr | None = Field(default=None, alias="createdBy")


class StrategyRead(StrategyBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
