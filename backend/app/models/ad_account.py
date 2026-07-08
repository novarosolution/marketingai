from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

AdProvider = Literal["meta", "google"]


class AdAccountRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    provider: AdProvider
    external_account_id: str = Field(alias="externalAccountId")
    name: str = ""
    currency: str = "INR"
    timezone: str = "Asia/Kolkata"
    status: str = "active"
    last_synced_at: datetime | None = Field(default=None, alias="lastSyncedAt")
