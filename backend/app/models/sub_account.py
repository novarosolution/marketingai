from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now
from app.models.portal import PortalBranding

SubAccountStatus = Literal["active", "paused", "trial"]


class UsageLimits(MongoModel):
    max_clients: int = Field(default=10, alias="maxClients")
    max_workflows: int = Field(default=50, alias="maxWorkflows")
    max_funnels: int = Field(default=20, alias="maxFunnels")
    max_ai_calls_monthly: int = Field(default=500, alias="maxAiCallsMonthly")


class UsageSnapshot(MongoModel):
    clients: int = 0
    workflows: int = 0
    funnels: int = 0
    ai_calls_month: int = Field(default=0, alias="aiCallsMonth")


class SubAccountBase(MongoModel):
    name: str
    slug: str = ""
    status: SubAccountStatus = "active"
    branding: PortalBranding = Field(default_factory=PortalBranding)
    usage_limits: UsageLimits = Field(default_factory=UsageLimits, alias="usageLimits")


class SubAccountCreate(SubAccountBase):
    pass


class SubAccountUpdate(MongoModel):
    name: str | None = None
    slug: str | None = None
    status: SubAccountStatus | None = None
    branding: PortalBranding | None = None
    usage_limits: UsageLimits | None = Field(default=None, alias="usageLimits")


class SubAccountRead(SubAccountBase):
    id: ObjectIdStr = Field(alias="_id")
    team_id: ObjectIdStr = Field(alias="teamId")
    usage: UsageSnapshot = Field(default_factory=UsageSnapshot)
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class ClientHealthRow(MongoModel):
    client_id: str = Field(alias="clientId")
    name: str
    status: str
    spend: float = 0
    leads: int = 0
    mrr: float = 0
    health_score: int = Field(alias="healthScore")
    roas: float = 0
    active_deals: int = Field(default=0, alias="activeDeals")
    pipeline_value: float = Field(default=0, alias="pipelineValue")
    overdue_invoices: int = Field(default=0, alias="overdueInvoices")
    pending_approvals: int = Field(default=0, alias="pendingApprovals")
    last_activity_at: str | None = Field(default=None, alias="lastActivityAt")
    sub_account_id: str | None = Field(default=None, alias="subAccountId")
    sub_account_name: str | None = Field(default=None, alias="subAccountName")
    churn_risk_pct: int | None = Field(default=None, alias="churnRiskPct")
    churn_reasons: list[str] = Field(default_factory=list, alias="churnReasons")


class TeamFeedItem(MongoModel):
    kind: str
    at: str | None = None
    title: str
    meta: dict = Field(default_factory=dict)
    client_id: str | None = Field(default=None, alias="clientId")
    client_name: str | None = Field(default=None, alias="clientName")


class FounderDashboardResponse(MongoModel):
    client_count: int = Field(alias="clientCount")
    total_active_deals: int = Field(alias="totalActiveDeals")
    total_pipeline_value: float = Field(default=0, alias="totalPipelineValue")
    total_overdue_invoices: int = Field(alias="totalOverdueInvoices")
    total_pending_approvals: int = Field(alias="totalPendingApprovals")
    avg_health_score: int = Field(alias="avgHealthScore")
    clients: list[ClientHealthRow]
    recent_activity: list[TeamFeedItem] = Field(default_factory=list, alias="recentActivity")


class AgencyOverviewResponse(MongoModel):
    sub_account_id: str = Field(alias="subAccountId")
    sub_account_name: str = Field(alias="subAccountName")
    total_spend: float = Field(alias="totalSpend")
    total_leads: int = Field(alias="totalLeads")
    total_mrr: float = Field(alias="totalMrr")
    client_count: int = Field(alias="clientCount")
    avg_health_score: int = Field(alias="avgHealthScore")
    clients: list[ClientHealthRow]


class CloneSetupRequest(MongoModel):
    name: str
    industry: str
    type: Literal["service", "product"] = "service"
    contact_email: str = Field(alias="contactEmail")
    contact_phone: str = Field(default="", alias="contactPhone")
    include_workflows: bool = Field(default=True, alias="includeWorkflows")
    include_funnels: bool = Field(default=True, alias="includeFunnels")
    include_content: bool = Field(default=True, alias="includeContent")


class CloneSetupResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    cloned: dict[str, int]
