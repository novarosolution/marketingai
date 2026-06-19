from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

PostStatus = Literal[
    "draft",
    "pending_approval",
    "scheduled",
    "publishing",
    "published",
    "failed",
]
ApprovalStatus = Literal["none", "pending", "approved", "rejected"]


class SocialMediaItem(MongoModel):
    url: str = ""
    type: str = "image"
    alt: str = ""


class PostStats(MongoModel):
    likes: int = 0
    comments: int = 0
    shares: int = 0
    impressions: int = 0
    reach: int = 0


class PostApproval(MongoModel):
    status: ApprovalStatus = "none"
    reviewed_by: str | None = Field(default=None, alias="reviewedBy")
    reviewed_at: datetime | None = Field(default=None, alias="reviewedAt")
    reviewer_type: Literal["agency", "client"] = Field(default="agency", alias="reviewerType")
    note: str = ""


class SocialPostBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    account_ids: list[str] = Field(default_factory=list, alias="accountIds")
    content: str = ""
    media: list[SocialMediaItem] = Field(default_factory=list)
    scheduled_at: datetime | None = Field(default=None, alias="scheduledAt")
    status: PostStatus = "draft"
    stats: PostStats = Field(default_factory=PostStats)
    approval: PostApproval = Field(default_factory=PostApproval)


class SocialPostCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    account_ids: list[str] = Field(default_factory=list, alias="accountIds")
    content: str = ""
    media: list[SocialMediaItem] = Field(default_factory=list)
    scheduled_at: datetime | None = Field(default=None, alias="scheduledAt")
    status: PostStatus = "draft"


class SocialPostUpdate(MongoModel):
    account_ids: list[str] | None = Field(default=None, alias="accountIds")
    content: str | None = None
    media: list[SocialMediaItem] | None = None
    scheduled_at: datetime | None = Field(default=None, alias="scheduledAt")
    status: PostStatus | None = None


class SocialPostRead(SocialPostBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    published_at: datetime | None = Field(default=None, alias="publishedAt")
    external_ids: dict[str, str] = Field(default_factory=dict, alias="externalIds")
    publish_error: str | None = Field(default=None, alias="publishError")
    account_names: list[str] = Field(default_factory=list, alias="accountNames")


class ApprovalAction(MongoModel):
    note: str = ""


class CalendarQuery(MongoModel):
    from_date: str = Field(alias="from")
    to_date: str = Field(alias="to")
