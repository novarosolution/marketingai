from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

EmailBlockType = Literal["header", "text", "button", "image", "divider"]


class EmailBlock(MongoModel):
    id: str
    type: EmailBlockType
    props: dict[str, Any] = Field(default_factory=dict)


class EmailTemplateBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    subject: str = ""
    html: str = ""
    blocks: list[EmailBlock] = Field(default_factory=list)


class EmailTemplateCreate(EmailTemplateBase):
    pass


class EmailTemplateUpdate(MongoModel):
    name: str | None = None
    subject: str | None = None
    html: str | None = None
    blocks: list[EmailBlock] | None = None


class EmailTemplateRead(EmailTemplateBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
