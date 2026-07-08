"""Dashboard analytics aggregation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.analytics import (
    ChannelsResponse,
    CrmSummaryResponse,
    FunnelResponse,
    OverviewResponse,
    RangeKey,
    SourcesResponse,
    TimeseriesResponse,
)
from app.models.attribution import AttributionModel, AttributionResponse
from app.services.client_access import assert_client_in_team
from app.services import analytics as analytics_service
from app.services.attribution import compute_attribution

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=OverviewResponse)
async def analytics_overview(
    _user: dict = Depends(get_current_user),
    client_id: str = Query(..., alias="clientId"),
    range: RangeKey = Query("30d"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> OverviewResponse:
    """KPIs (ROAS, leads, conversion, spend vs budget) with period-over-period deltas."""
    data = await analytics_service.get_overview(db, client_id, range)
    return OverviewResponse.model_validate(data)


@router.get("/crm-summary", response_model=CrmSummaryResponse)
async def analytics_crm_summary(
    user: dict = Depends(get_current_user),
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CrmSummaryResponse:
    """CRM KPIs for dashboard — MQL/SQL counts, pipeline value, pending approvals."""
    await assert_client_in_team(db, user, client_id)
    data = await analytics_service.get_crm_summary(db, client_id)
    return CrmSummaryResponse.model_validate(data)


@router.get("/timeseries", response_model=TimeseriesResponse)
async def analytics_timeseries(
    _user: dict = Depends(get_current_user),
    client_id: str = Query(..., alias="clientId"),
    metric: str = Query("spend"),
    range: RangeKey = Query("30d"),
    include_prior: bool = Query(False, alias="includePrior"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> TimeseriesResponse:
    """Daily chart series for a single metric."""
    data = await analytics_service.get_timeseries(
        db, client_id, metric, range, include_prior=include_prior
    )
    return TimeseriesResponse.model_validate(data)


@router.get("/channels", response_model=ChannelsResponse)
async def analytics_channels(
    _user: dict = Depends(get_current_user),
    client_id: str = Query(..., alias="clientId"),
    range: RangeKey = Query("30d"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ChannelsResponse:
    """Per-channel spend, revenue, and ROAS."""
    data = await analytics_service.get_channels(db, client_id, range)
    return ChannelsResponse.model_validate(data)


@router.get("/funnel", response_model=FunnelResponse)
async def analytics_funnel(
    _user: dict = Depends(get_current_user),
    client_id: str = Query(..., alias="clientId"),
    range: RangeKey = Query("30d"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FunnelResponse:
    """Reach → impressions → clicks → leads → customers funnel."""
    data = await analytics_service.get_funnel(db, client_id, range)
    return FunnelResponse.model_validate(data)


@router.get("/sources", response_model=SourcesResponse)
async def analytics_sources(
    _user: dict = Depends(get_current_user),
    client_id: str = Query(..., alias="clientId"),
    range: RangeKey = Query("30d"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SourcesResponse:
    """Traffic source breakdown by click share."""
    data = await analytics_service.get_sources(db, client_id, range)
    return SourcesResponse.model_validate(data)


@router.get("/attribution", response_model=AttributionResponse)
async def analytics_attribution(
    _user: dict = Depends(get_current_user),
    client_id: str = Query(..., alias="clientId"),
    model: AttributionModel = Query("linear"),
    range: RangeKey = Query("30d"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AttributionResponse:
    """Multi-touch attribution: first-touch, last-touch, or linear credit."""
    days_map = {"7d": 7, "30d": 30, "90d": 90, "6m": 180}
    data = await compute_attribution(
        db, client_id, model=model, days=days_map.get(range, 30)
    )
    return AttributionResponse.model_validate(data)
