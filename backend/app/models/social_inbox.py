from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

InteractionType = Literal["comment", "dm"]
InteractionDirection = Literal["inbound", "outbound"]
InteractionStatus = Literal["unread", "read", "replied"]


class SocialInteractionBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    account_id: ObjectIdStr = Field(alias="accountId")
    platform: str
    type: InteractionType
    external_id: str = Field(default="", alias="externalId")
    post_id: str | None = Field(default=None, alias="postId")
    author_name: str = Field(default="", alias="authorName")
    author_handle: str = Field(default="", alias="authorHandle")
    body: str = ""
    direction: InteractionDirection = "inbound"
    status: InteractionStatus = "unread"


class SocialInteractionRead(SocialInteractionBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    account_name: str | None = Field(default=None, alias="accountName")


class SocialReplyCreate(MongoModel):
    body: str = Field(min_length=1, max_length=2000)
