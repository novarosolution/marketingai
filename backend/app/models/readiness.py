"""Setup & readiness checklist API models."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel

ReadinessStatus = Literal["done", "missing", "partial"]


class ReadinessItem(MongoModel):
    id: str
    label: str
    status: ReadinessStatus
    detail: str = ""
    live_mock: str | None = Field(default=None, alias="liveMock")
    fix_href: str | None = Field(default=None, alias="fixHref")
    fix_label: str | None = Field(default=None, alias="fixLabel")
    dashboard_url: str | None = Field(default=None, alias="dashboardUrl")


class ReadinessSection(MongoModel):
    id: str
    title: str
    items: list[ReadinessItem]
    score_pct: float = Field(alias="scorePct")


class WebhookReadinessItem(MongoModel):
    id: str
    provider: str
    label: str
    method: str
    url: str
    verification: str = ""
    last_received_at: datetime | None = Field(default=None, alias="lastReceivedAt")
    status: ReadinessStatus


class ClientReadinessItem(MongoModel):
    client_id: str = Field(alias="clientId")
    name: str
    completeness_pct: float = Field(alias="completenessPct")
    status: ReadinessStatus
    breakdown: dict[str, ReadinessStatus]
    fix_href: str = Field(alias="fixHref")
    current_step: str | None = Field(default=None, alias="currentStep")


class ReadinessChecklist(MongoModel):
    generated_at: datetime = Field(alias="generatedAt")
    env: str
    ready_pct: float = Field(alias="readyPct")
    core_config: ReadinessSection = Field(alias="coreConfig")
    ai_providers: ReadinessSection = Field(alias="aiProviders")
    marketing_providers: ReadinessSection = Field(alias="marketingProviders")
    webhooks: list[WebhookReadinessItem]
    clients: list[ClientReadinessItem]
    production: ReadinessSection
    tests_passing: bool | None = Field(default=None, alias="testsPassing")
    tests_message: str | None = Field(default=None, alias="testsMessage")
