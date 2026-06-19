from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

ActivityType = Literal["note", "call", "email", "whatsapp", "meeting", "status"]


class ActivityBase(MongoModel):
    contact_id: ObjectIdStr = Field(alias="contactId")
    type: ActivityType
    body: str = ""
    by: str = ""
    at: datetime = Field(default_factory=utc_now)
    scoring_event: str | None = Field(default=None, alias="scoringEvent")


class ActivityCreate(ActivityBase):
    pass


class ActivityUpdate(MongoModel):
    type: ActivityType | None = None
    body: str | None = None
    by: str | None = None
    at: datetime | None = None


class ActivityRead(ActivityBase):
    id: ObjectIdStr = Field(alias="_id")
