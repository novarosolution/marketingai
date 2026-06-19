from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

TemplateStatus = Literal["approved", "pending", "rejected"]


class WhatsAppTemplateBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    wa_template_name: str = Field(alias="waTemplateName")
    language: str = "en"
    category: str = "MARKETING"
    status: TemplateStatus = "approved"
    body: str = ""
    variables: list[str] = Field(default_factory=list)


class WhatsAppTemplateCreate(WhatsAppTemplateBase):
    pass


class WhatsAppTemplateUpdate(MongoModel):
    name: str | None = None
    wa_template_name: str | None = Field(default=None, alias="waTemplateName")
    language: str | None = None
    body: str | None = None
    variables: list[str] | None = None
    status: TemplateStatus | None = None


class WhatsAppTemplateRead(WhatsAppTemplateBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class AutoReplyRule(MongoModel):
    keyword: str
    reply: str
    enabled: bool = True


class MessagingSettings(MongoModel):
    client_id: str = Field(alias="clientId")
    auto_replies: list[AutoReplyRule] = Field(default_factory=list, alias="autoReplies")
    default_whatsapp_reply: str = Field(
        default="Thanks for your message! Our team will respond shortly.",
        alias="defaultWhatsappReply",
    )
