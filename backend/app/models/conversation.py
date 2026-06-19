from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

MessageRole = Literal["user", "assistant", "system"]


class Message(MongoModel):
    role: MessageRole
    content: str
    ts: datetime = Field(default_factory=utc_now)


class ConversationBase(MongoModel):
    user_id: ObjectIdStr = Field(alias="userId")
    title: str
    messages: list[Message] = Field(default_factory=list)


class ConversationCreate(ConversationBase):
    pass


class ConversationUpdate(MongoModel):
    title: str | None = None
    messages: list[Message] | None = None


class ConversationRead(ConversationBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    updated_at: datetime = Field(alias="updatedAt", default_factory=utc_now)
