from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

NotificationType = Literal[
    "mention",
    "comment",
    "approval",
    "task_assigned",
    "task_due",
    "activity",
    "deal_at_risk",
    "message",
    "reminder",
    "system",
    "daily_briefing",
]


class NotificationRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    user_id: ObjectIdStr = Field(alias="userId")
    client_id: str = Field(default="", alias="clientId")
    type: NotificationType
    title: str
    body: str = ""
    link: str = ""
    read: bool = False
    email_sent: bool = Field(default=False, alias="emailSent")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class NotificationMarkRead(MongoModel):
    ids: list[str] = Field(default_factory=list)
