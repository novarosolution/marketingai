from datetime import datetime
from typing import Any

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now


class GbpPost(MongoModel):
    id: str = ""
    summary: str = ""
    call_to_action: str = Field(default="", alias="callToAction")
    state: str = "LIVE"
    created_at: datetime | None = Field(default=None, alias="createdAt")


class GbpReview(MongoModel):
    id: str = ""
    author: str = ""
    rating: int = 5
    comment: str = ""
    reply: str = ""
    create_time: datetime | None = Field(default=None, alias="createTime")


class GbpInsights(MongoModel):
    views: int = 0
    searches: int = 0
    actions: int = 0
    period: str = "28d"


class GbpProfileBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    gbp_account_id: str = Field(alias="gbpAccountId")
    location_name: str = Field(default="", alias="locationName")
    posts: list[GbpPost] = Field(default_factory=list)
    reviews: list[GbpReview] = Field(default_factory=list)
    insights: GbpInsights = Field(default_factory=GbpInsights)


class GbpPostCreate(MongoModel):
    summary: str = Field(min_length=1, max_length=1500)
    call_to_action: str = Field(default="LEARN_MORE", alias="callToAction")


class GbpProfileRead(GbpProfileBase):
    id: ObjectIdStr = Field(alias="_id")
    updated_at: datetime = Field(alias="updatedAt", default_factory=utc_now)


class SeoAuditRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    url: str


class SeoAuditIssue(MongoModel):
    severity: str
    message: str


class SeoAuditResponse(MongoModel):
    url: str
    score: int
    title: str = ""
    meta_description: str = Field(default="", alias="metaDescription")
    h1_count: int = Field(default=0, alias="h1Count")
    issues: list[SeoAuditIssue] = Field(default_factory=list)
    checks: dict[str, Any] = Field(default_factory=dict)
