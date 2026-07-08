"""Agency SaaS billing models."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

PlanTier = Literal["starter", "growth", "agency", "enterprise"]


class PlanLimits(MongoModel):
    max_clients: int = Field(default=5, alias="maxClients")
    max_workflows: int = Field(default=10, alias="maxWorkflows")
    max_funnels: int = Field(default=5, alias="maxFunnels")
    max_ai_calls_monthly: int = Field(default=500, alias="maxAiCallsMonthly")
    max_team_members: int = Field(default=3, alias="maxTeamMembers")


class SubscriptionRead(MongoModel):
    team_id: ObjectIdStr = Field(alias="teamId")
    plan: PlanTier = "starter"
    status: Literal["active", "trialing", "past_due", "cancelled"] = "active"
    current_period_start: datetime = Field(alias="currentPeriodStart")
    current_period_end: datetime = Field(alias="currentPeriodEnd")
    limits: PlanLimits = Field(default_factory=PlanLimits)
    amount_inr: float = Field(default=0, alias="amountInr")
    currency: str = "INR"


class ClientUsageRow(MongoModel):
    client_id: str = Field(alias="clientId")
    client_name: str = Field(alias="clientName")
    workflows: int = 0
    funnels: int = 0
    ai_calls_month: int = Field(default=0, alias="aiCallsMonth")
    integrations_connected: int = Field(default=0, alias="integrationsConnected")
    limits: dict[str, int] = Field(default_factory=dict)
    over_limit: dict[str, bool] = Field(default_factory=dict, alias="overLimit")


class BillingUsageResponse(MongoModel):
    team_usage: dict[str, int] = Field(alias="teamUsage")
    limits: PlanLimits
    clients: list[ClientUsageRow] = Field(default_factory=list)
