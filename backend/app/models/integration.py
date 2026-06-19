from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr

IntegrationProvider = Literal["meta", "google_ads", "ga4"]
IntegrationStatus = Literal["connected", "disconnected", "error", "pending"]


class IntegrationBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    provider: IntegrationProvider
    account_id: str = Field(alias="accountId")
    access_token: str = Field(alias="accessToken")
    refresh_token: str = Field(default="", alias="refreshToken")
    status: IntegrationStatus = "pending"
    last_synced_at: datetime | None = Field(default=None, alias="lastSyncedAt")


class IntegrationCreate(IntegrationBase):
    pass


class IntegrationUpdate(MongoModel):
    client_id: ObjectIdStr | None = Field(default=None, alias="clientId")
    provider: IntegrationProvider | None = None
    account_id: str | None = Field(default=None, alias="accountId")
    access_token: str | None = Field(default=None, alias="accessToken")
    refresh_token: str | None = Field(default=None, alias="refreshToken")
    status: IntegrationStatus | None = None
    last_synced_at: datetime | None = Field(default=None, alias="lastSyncedAt")


class IntegrationRead(IntegrationBase):
    id: ObjectIdStr = Field(alias="_id")
