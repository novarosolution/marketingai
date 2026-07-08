"""Settings models: team, notification prefs, API keys, webhooks."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.models.common import MongoModel, ObjectIdStr, utc_now
from app.models.user import UserRole

IntegrationHubKind = Literal[
    "meta",
    "google_ads",
    "ga4",
    "whatsapp",
    "email",
    "payments",
    "google_calendar",
    "webhooks",
    "zapier",
]


class IntegrationHubItem(MongoModel):
    kind: IntegrationHubKind
    label: str
    status: Literal["connected", "disconnected", "error", "configured", "pending"]
    client_id: str | None = Field(default=None, alias="clientId")
    account_id: str = Field(default="", alias="accountId")
    integration_id: str | None = Field(default=None, alias="integrationId")
    last_synced_at: datetime | None = Field(default=None, alias="lastSyncedAt")
    detail: str = ""
    connect_url: str | None = Field(default=None, alias="connectUrl")
    disconnect_url: str | None = Field(default=None, alias="disconnectUrl")


class TeamMemberUpdate(MongoModel):
    role: UserRole


class TeamInviteRequest(MongoModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    role: UserRole = "member"
    password: str = Field(min_length=8, max_length=128)


class NotificationPrefs(MongoModel):
    email_mentions: bool = Field(default=True, alias="emailMentions")
    email_tasks: bool = Field(default=True, alias="emailTasks")
    email_briefing: bool = Field(default=True, alias="emailBriefing")
    email_approvals: bool = Field(default=True, alias="emailApprovals")
    in_app_all: bool = Field(default=True, alias="inAppAll")
    in_app_approvals: bool = Field(default=True, alias="inAppApprovals")
    in_app_deals_at_risk: bool = Field(default=True, alias="inAppDealsAtRisk")
    in_app_messages: bool = Field(default=True, alias="inAppMessages")
    in_app_reminders: bool = Field(default=True, alias="inAppReminders")
    in_app_system: bool = Field(default=True, alias="inAppSystem")
    in_app_mentions: bool = Field(default=True, alias="inAppMentions")
    in_app_tasks: bool = Field(default=True, alias="inAppTasks")
    digest_daily: bool = Field(default=False, alias="digestDaily")
    push_enabled: bool = Field(default=True, alias="pushEnabled")
    push_approvals: bool = Field(default=True, alias="pushApprovals")
    push_deals_at_risk: bool = Field(default=True, alias="pushDealsAtRisk")
    push_messages: bool = Field(default=True, alias="pushMessages")
    push_appointments: bool = Field(default=True, alias="pushAppointments")
    push_briefing: bool = Field(default=True, alias="pushBriefing")


class ApiKeyCreate(MongoModel):
    name: str = Field(min_length=1, max_length=80)


class ApiKeyRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    name: str
    key_prefix: str = Field(alias="keyPrefix")
    created_by: ObjectIdStr = Field(alias="createdBy")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    last_used_at: datetime | None = Field(default=None, alias="lastUsedAt")


class ApiKeyCreated(MongoModel):
    key: str
    api_key: ApiKeyRead = Field(alias="apiKey")


class WebhookConfig(MongoModel):
    id: ObjectIdStr | None = Field(default=None, alias="_id")
    client_id: str | None = Field(default=None, alias="clientId")
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=8, max_length=2048)
    events: list[str] = Field(default_factory=lambda: ["*"])
    active: bool = True

    @field_validator("url")
    @classmethod
    def url_must_be_https(cls, v: str) -> str:
        if not v.startswith("https://"):
            raise ValueError("Webhook URL must use HTTPS")
        return v


class WebhookConfigRead(WebhookConfig):
    id: ObjectIdStr = Field(alias="_id")
    last_triggered_at: datetime | None = Field(default=None, alias="lastTriggeredAt")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
