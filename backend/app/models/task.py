from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

TaskStatus = Literal["todo", "in_progress", "done", "cancelled"]
TaskPriority = Literal["low", "medium", "high", "urgent"]


class RelatedTo(MongoModel):
    type: str = ""
    id: str = ""


class TaskRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    title: str
    assignee_id: str = Field(default="", alias="assigneeId")
    assignee_name: str = Field(default="", alias="assigneeName")
    due: datetime | None = None
    status: TaskStatus = "todo"
    priority: TaskPriority = "medium"
    related_to: RelatedTo = Field(default_factory=RelatedTo, alias="relatedTo")
    created_by: str = Field(default="", alias="createdBy")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    updated_at: datetime | None = Field(default=None, alias="updatedAt")


class TaskCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    title: str = Field(min_length=1)
    assignee_id: str = Field(default="", alias="assigneeId")
    due: datetime | None = None
    status: TaskStatus = "todo"
    priority: TaskPriority = "medium"
    related_to: RelatedTo = Field(default_factory=RelatedTo, alias="relatedTo")


class TaskUpdate(MongoModel):
    title: str | None = None
    assignee_id: str | None = Field(default=None, alias="assigneeId")
    due: datetime | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    related_to: RelatedTo | None = Field(default=None, alias="relatedTo")
