from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

ApprovalStatus = Literal["pending", "approved", "rejected"]
ApprovalResourceType = Literal[
    "social_post",
    "content",
    "invoice",
    "estimate",
    "insight",
    "generic",
]


class ApprovalRequestCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    resource_type: ApprovalResourceType = Field(alias="resourceType")
    resource_id: str = Field(alias="resourceId")
    resource_label: str = Field(default="", alias="resourceLabel")
    assignee_id: str = Field(default="", alias="assigneeId")
    note: str = ""


class ApprovalAction(MongoModel):
    note: str = ""


class ApprovalRequestRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    resource_type: ApprovalResourceType = Field(alias="resourceType")
    resource_id: str = Field(alias="resourceId")
    resource_label: str = Field(default="", alias="resourceLabel")
    requested_by: str = Field(alias="requestedBy")
    requested_by_name: str = Field(default="", alias="requestedByName")
    assignee_id: str = Field(default="", alias="assigneeId")
    assignee_name: str = Field(default="", alias="assigneeName")
    status: ApprovalStatus = "pending"
    note: str = ""
    review_note: str = Field(default="", alias="reviewNote")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    reviewed_at: datetime | None = Field(default=None, alias="reviewedAt")
