from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

AppointmentStatus = Literal["scheduled", "confirmed", "cancelled", "completed", "no_show"]


class AppointmentRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    contact_id: ObjectIdStr = Field(alias="contactId")
    service: str
    start: datetime
    end: datetime
    status: AppointmentStatus = "scheduled"
    reminder_sent: bool = Field(default=False, alias="reminderSent")
    google_event_id: str = Field(default="", alias="googleEventId")
    contact_name: str = Field(default="", alias="contactName")


class AppointmentCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    contact_id: str = Field(alias="contactId")
    service: str
    start: datetime
    end: datetime
    status: AppointmentStatus = "scheduled"


class AppointmentUpdate(MongoModel):
    service: str | None = None
    start: datetime | None = None
    end: datetime | None = None
    status: AppointmentStatus | None = None


class PublicBookingRequest(MongoModel):
    name: str = Field(min_length=1)
    email: str = ""
    phone: str = ""
    service: str
    start: datetime
    consent: bool = False
