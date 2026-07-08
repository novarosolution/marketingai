from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

StageAutomationAction = Literal["create_task", "log_activity"]


class StageAutomation(MongoModel):
    stage: str
    action: StageAutomationAction
    config: dict = Field(default_factory=dict)


class PipelineBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    stages: list[str] = Field(default_factory=list)
    rotting_days: int = Field(default=14, alias="rottingDays", ge=1, le=365)
    stage_automations: list[StageAutomation] = Field(
        default_factory=list, alias="stageAutomations"
    )


class PipelineCreate(PipelineBase):
    pass


class PipelineUpdate(MongoModel):
    name: str | None = None
    stages: list[str] | None = None
    rotting_days: int | None = Field(default=None, alias="rottingDays", ge=1, le=365)
    stage_automations: list[StageAutomation] | None = Field(
        default=None, alias="stageAutomations"
    )


class PipelineRead(PipelineBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
