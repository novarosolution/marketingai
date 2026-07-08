from datetime import datetime

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now


class TimeRange(MongoModel):
    start: str = "09:00"
    end: str = "17:00"


class ServiceOption(MongoModel):
    name: str
    duration_minutes: int = Field(default=30, alias="durationMinutes")


class AvailabilityRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    booking_slug: str = Field(alias="bookingSlug")
    timezone: str = "Asia/Kolkata"
    slot_duration_minutes: int = Field(default=30, alias="slotDurationMinutes")
    buffer_minutes: int = Field(default=15, alias="bufferMinutes")
    reminder_hours_before: int = Field(default=24, alias="reminderHoursBefore")
    reminder_channels: list[str] = Field(
        default_factory=lambda: ["whatsapp", "sms"], alias="reminderChannels"
    )
    services: list[ServiceOption] = Field(default_factory=list)
    weekly_hours: dict[str, list[TimeRange]] = Field(default_factory=dict, alias="weeklyHours")
    enabled: bool = True
    google_calendar_id: str = Field(default="", alias="googleCalendarId")
    updated_at: datetime = Field(alias="updatedAt", default_factory=utc_now)


class AvailabilityUpdate(MongoModel):
    booking_slug: str | None = Field(default=None, alias="bookingSlug")
    timezone: str | None = None
    slot_duration_minutes: int | None = Field(default=None, alias="slotDurationMinutes")
    buffer_minutes: int | None = Field(default=None, alias="bufferMinutes")
    reminder_hours_before: int | None = Field(default=None, alias="reminderHoursBefore")
    reminder_channels: list[str] | None = Field(default=None, alias="reminderChannels")
    services: list[ServiceOption] | None = None
    weekly_hours: dict[str, list[TimeRange]] | None = Field(default=None, alias="weeklyHours")
    enabled: bool | None = None
    google_calendar_id: str | None = Field(default=None, alias="googleCalendarId")
