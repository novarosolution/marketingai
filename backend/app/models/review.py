from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

ReviewSource = Literal["google", "fb"]


class ReviewRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    source: ReviewSource
    rating: int = Field(ge=1, le=5)
    text: str = ""
    author: str = ""
    replied_at: datetime | None = Field(default=None, alias="repliedAt")
    reply_text: str = Field(default="", alias="replyText")
    external_id: str = Field(default="", alias="externalId")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class ReviewReplyCreate(MongoModel):
    reply: str = Field(min_length=1, max_length=2000)


class ReviewRequestCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    contact_id: str = Field(alias="contactId")
    channels: list[Literal["whatsapp", "sms", "email"]] = Field(default_factory=lambda: ["whatsapp"])
    trigger: Literal["purchase", "visit"] = "purchase"
    google_link: str = Field(default="", alias="googleLink")
    fb_link: str = Field(default="", alias="fbLink")


class ReviewTrendPoint(MongoModel):
    date: str
    avg_rating: float = Field(alias="avgRating")
    count: int = 0


class ReviewStatsResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    avg_rating: float = Field(alias="avgRating")
    total: int = 0
    unreplied: int = 0
    by_source: dict[str, int] = Field(default_factory=dict, alias="bySource")
    trend: list[ReviewTrendPoint] = Field(default_factory=list)
