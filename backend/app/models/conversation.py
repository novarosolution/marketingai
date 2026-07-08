from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

MessageRole = Literal["user", "assistant", "system"]


class Message(MongoModel):
    role: MessageRole
    content: str
    ts: datetime = Field(default_factory=utc_now)
    ai_trace: dict | None = Field(default=None, alias="aiTrace")
    tools_used: list[str] = Field(default_factory=list, alias="toolsUsed")
    attachments: list[dict] = Field(default_factory=list)
    proposed_actions: list[dict] = Field(default_factory=list, alias="proposedActions")
    context_used: dict | None = Field(default=None, alias="contextUsed")
    memories_used: list[dict] = Field(default_factory=list, alias="memoriesUsed")


class ConversationBase(MongoModel):
    user_id: ObjectIdStr = Field(alias="userId")
    title: str
    messages: list[Message] = Field(default_factory=list)
    kind: str = Field(default="strategist")
    pinned: bool = False
    client_id: str | None = Field(default=None, alias="clientId")


class ConversationCreate(ConversationBase):
    pass


class ConversationUpdate(MongoModel):
    title: str | None = None
    messages: list[Message] | None = None
    pinned: bool | None = None


class ConversationPatch(MongoModel):
    title: str | None = None
    pinned: bool | None = None


class ConversationRead(ConversationBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    updated_at: datetime = Field(alias="updatedAt", default_factory=utc_now)
