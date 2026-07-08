from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr

ContentDay = Literal["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
ContentPlatform = Literal["ig", "fb", "wa", "google"]
ContentStatus = Literal["idea", "scheduled", "posted"]


class ContentBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    week_of: date = Field(alias="weekOf")
    day: ContentDay
    platform: ContentPlatform
    idea: str
    caption: str = ""
    status: ContentStatus = "idea"
    scheduled_at: datetime | None = Field(default=None, alias="scheduledAt")


class ContentCreate(ContentBase):
    pass


class ContentUpdate(MongoModel):
    client_id: ObjectIdStr | None = Field(default=None, alias="clientId")
    week_of: date | None = Field(default=None, alias="weekOf")
    day: ContentDay | None = None
    platform: ContentPlatform | None = None
    idea: str | None = None
    caption: str | None = None
    status: ContentStatus | None = None
    scheduled_at: datetime | None = Field(default=None, alias="scheduledAt")


class ContentRead(ContentBase):
    id: ObjectIdStr = Field(alias="_id")
