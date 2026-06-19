from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

SocialPlatform = Literal["ig", "fb", "linkedin", "google"]
AccountStatus = Literal["connected", "expired", "disconnected"]


class SocialAccountBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    platform: SocialPlatform
    display_name: str = Field(alias="displayName")
    external_id: str = Field(default="", alias="externalId")
    page_id: str = Field(default="", alias="pageId")
    ig_business_id: str = Field(default="", alias="igBusinessId")
    status: AccountStatus = "connected"
    avatar_url: str = Field(default="", alias="avatarUrl")


class SocialAccountRead(SocialAccountBase):
    id: ObjectIdStr = Field(alias="_id")
    connected_at: datetime = Field(alias="connectedAt", default_factory=utc_now)


class SocialConnectResponse(MongoModel):
    url: str
