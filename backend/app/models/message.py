from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

MessageChannel = Literal["sms", "whatsapp"]
MessageDirection = Literal["inbound", "outbound"]
MessageStatus = Literal[
    "queued", "sent", "delivered", "read", "failed", "received"
]


class MessageBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    contact_id: ObjectIdStr = Field(alias="contactId")
    channel: MessageChannel
    direction: MessageDirection
    body: str = ""
    template_id: str | None = Field(default=None, alias="templateId")
    status: MessageStatus = "queued"
    external_id: str | None = Field(default=None, alias="externalId")


class MessageCreate(MongoModel):
    contact_id: str = Field(alias="contactId")
    channel: MessageChannel
    body: str = Field(min_length=1, max_length=4096)
    template_id: str | None = Field(default=None, alias="templateId")


class MessageRead(MessageBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    contact_name: str | None = Field(default=None, alias="contactName")


class ThreadSummary(MongoModel):
    contact_id: str = Field(alias="contactId")
    contact_name: str = Field(alias="contactName")
    phone: str = ""
    channel: MessageChannel
    last_body: str = Field(alias="lastBody")
    last_at: datetime = Field(alias="lastAt")
    unread: int = 0


class BroadcastRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    segment_id: str = Field(alias="segmentId")
    channel: MessageChannel
    body: str = ""
    template_id: str | None = Field(default=None, alias="templateId")


class BroadcastResult(MongoModel):
    sent: int
    skipped: int
    errors: list[str] = Field(default_factory=list)
