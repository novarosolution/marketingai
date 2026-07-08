from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now
from app.models.email_template import EmailBlock

EmailCampaignStatus = Literal["draft", "scheduled", "sent"]


class EmailCampaignStats(MongoModel):
    sent: int = 0
    opens: int = 0
    clicks: int = 0
    unsub: int = 0


class EmailCampaignBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    subject: str = ""
    html: str = ""
    blocks: list[EmailBlock] = Field(default_factory=list)
    segment_id: ObjectIdStr | None = Field(default=None, alias="segmentId")
    status: EmailCampaignStatus = "draft"
    scheduled_at: datetime | None = Field(default=None, alias="scheduledAt")
    stats: EmailCampaignStats = Field(default_factory=EmailCampaignStats)


class EmailCampaignCreate(EmailCampaignBase):
    pass


class EmailCampaignUpdate(MongoModel):
    name: str | None = None
    subject: str | None = None
    html: str | None = None
    blocks: list[EmailBlock] | None = None
    segment_id: ObjectIdStr | None = Field(default=None, alias="segmentId")
    status: EmailCampaignStatus | None = None
    scheduled_at: datetime | None = Field(default=None, alias="scheduledAt")


class EmailCampaignRead(EmailCampaignBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class EmailCampaignSendResult(MongoModel):
    campaign_id: str = Field(alias="campaignId")
    sent: int
    skipped: int
    errors: list[str] = Field(default_factory=list)
