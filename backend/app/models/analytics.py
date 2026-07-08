from typing import Literal

from datetime import datetime

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr

RangeKey = Literal["7d", "30d", "90d", "6m"]


class KPIDeltas(MongoModel):
    roas: float | None = None
    leads: float | None = None
    conversion_rate: float | None = Field(default=None, alias="conversionRate")
    spend: float | None = None
    revenue: float | None = None


class KPIValues(MongoModel):
    roas: float
    leads: int
    conversions: int
    conversion_rate: float = Field(alias="conversionRate")
    spend: float
    revenue: float
    budget: float
    spend_vs_budget: float = Field(alias="spendVsBudget")


class OverviewResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    range: RangeKey
    data_source: Literal["live", "seeded"] = Field(alias="dataSource")
    kpis: KPIValues
    deltas: KPIDeltas


class TimeseriesPoint(MongoModel):
    date: str
    value: float


class TimeseriesResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    metric: str
    range: RangeKey
    series: list[TimeseriesPoint]
    prior_series: list[TimeseriesPoint] | None = Field(default=None, alias="priorSeries")


class ChannelROI(MongoModel):
    channel: str
    spend: float
    revenue: float
    leads: int
    conversions: int
    roas: float


class ChannelsResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    range: RangeKey
    channels: list[ChannelROI]


class FunnelStage(MongoModel):
    stage: str
    value: int
    rate: float


class FunnelResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    range: RangeKey
    funnel: list[FunnelStage]


class SourceBreakdown(MongoModel):
    source: str
    clicks: int
    share: float


class SourcesResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    range: RangeKey
    sources: list[SourceBreakdown]


class CrmSummaryResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    mql_count: int = Field(alias="mqlCount")
    sql_count: int = Field(alias="sqlCount")
    open_deals: int = Field(alias="openDeals")
    pipeline_value: float = Field(alias="pipelineValue")
    pending_approvals: int = Field(alias="pendingApprovals")


class SyncResponse(MongoModel):
    integrations_synced: int = Field(alias="integrationsSynced")
    rows_upserted: int = Field(alias="rowsUpserted")
    errors: int
    total_integrations: int = Field(alias="totalIntegrations")


class IntegrationStatusItem(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    provider: str
    account_id: str = Field(alias="accountId")
    status: str
    last_synced_at: datetime | None = Field(default=None, alias="lastSyncedAt")
