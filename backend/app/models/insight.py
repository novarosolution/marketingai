from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

InsightType = Literal["good", "warn", "act"]
ApprovalStatus = Literal["none", "pending", "approved", "rejected"]
ExecutionStatus = Literal["none", "pending", "done", "failed"]
ActionKind = Literal["pause", "resume", "budget", "scale", "shift"]


class InsightAction(MongoModel):
    kind: ActionKind = "shift"
    target_type: str = Field(default="ad_set", alias="targetType")
    target_id: str = Field(default="", alias="targetId")
    payload: dict[str, Any] = Field(default_factory=dict)


class InsightApproval(MongoModel):
    status: ApprovalStatus = "none"
    reviewed_by: str = Field(default="", alias="reviewedBy")
    reviewed_at: datetime | None = Field(default=None, alias="reviewedAt")
    note: str = ""


class InsightExecution(MongoModel):
    status: ExecutionStatus = "none"
    executed_at: datetime | None = Field(default=None, alias="executedAt")
    error: str = ""


class InsightBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    type: InsightType
    text: str
    source_metric_ids: list[ObjectIdStr] = Field(
        default_factory=list, alias="sourceMetricIds"
    )
    category: str = "general"
    action: InsightAction = Field(default_factory=InsightAction)
    approval: InsightApproval = Field(default_factory=InsightApproval)
    execution: InsightExecution = Field(default_factory=InsightExecution)


class InsightCreate(InsightBase):
    pass


class InsightUpdate(MongoModel):
    client_id: ObjectIdStr | None = Field(default=None, alias="clientId")
    type: InsightType | None = None
    text: str | None = None
    source_metric_ids: list[ObjectIdStr] | None = Field(
        default=None, alias="sourceMetricIds"
    )


class InsightRead(InsightBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class ApprovalNote(MongoModel):
    note: str = ""
