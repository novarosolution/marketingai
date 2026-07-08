"""Predictive intelligence response models — all outputs are estimates."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel

PredictionKind = Literal[
    "lead_score",
    "deal",
    "churn",
    "send_time",
    "ad_forecast",
]

ConfidenceLevel = Literal["low", "medium", "high"]


class DraftActionSuggestion(MongoModel):
    proposal_kind: str = Field(alias="proposalKind")
    label: str
    payload: dict[str, Any] = Field(default_factory=dict)


class PredictionBase(MongoModel):
    kind: PredictionKind
    is_estimate: bool = Field(default=True, alias="isEstimate")
    confidence: ConfidenceLevel = "medium"
    score: float | None = None
    reasons: list[str] = Field(default_factory=list)
    pattern_summary: str = Field(default="", alias="patternSummary")
    recommendation: str = ""
    suggested_action: DraftActionSuggestion | None = Field(
        default=None, alias="suggestedAction"
    )
    entity_id: str | None = Field(default=None, alias="entityId")
    entity_label: str | None = Field(default=None, alias="entityLabel")
    client_id: str | None = Field(default=None, alias="clientId")
    meta: dict[str, Any] = Field(default_factory=dict)
    narrative_trace: dict[str, Any] | None = Field(default=None, alias="narrativeTrace")


class LeadScorePrediction(PredictionBase):
    kind: Literal["lead_score"] = "lead_score"
    current_score: int = Field(default=0, alias="currentScore")
    predictive_score: int = Field(default=0, alias="predictiveScore")


class DealPredictionItem(PredictionBase):
    kind: Literal["deal"] = "deal"
    win_probability: int = Field(default=0, alias="winProbability")
    at_risk: bool = Field(default=False, alias="atRisk")
    deal_title: str = Field(default="", alias="dealTitle")
    deal_value: float = Field(default=0, alias="dealValue")
    stage: str = ""


class DealsPredictionResponse(MongoModel):
    items: list[DealPredictionItem] = Field(default_factory=list)
    is_estimate: bool = Field(default=True, alias="isEstimate")


class ChurnPrediction(PredictionBase):
    kind: Literal["churn"] = "churn"
    churn_risk_pct: int = Field(default=0, alias="churnRiskPct")


class SendTimeWindow(MongoModel):
    day_of_week: str = Field(alias="dayOfWeek")
    hour_start: int = Field(alias="hourStart")
    hour_end: int = Field(alias="hourEnd")
    score: float = 0
    audience: str = "all"


class SendTimePrediction(PredictionBase):
    kind: Literal["send_time"] = "send_time"
    channel: Literal["email", "social"] = "email"
    windows: list[SendTimeWindow] = Field(default_factory=list)
    timezone: str = "Asia/Kolkata"


class AdForecastItem(MongoModel):
    entity_type: str = Field(alias="entityType")
    entity_id: str = Field(alias="entityId")
    name: str
    pacing_status: str = Field(alias="pacingStatus")
    pacing_pct: float = Field(alias="pacingPct")
    forecast_spend_7d: float = Field(alias="forecastSpend7d")
    daily_budget: float = Field(alias="dailyBudget")
    reasons: list[str] = Field(default_factory=list)


class AdForecastPrediction(PredictionBase):
    kind: Literal["ad_forecast"] = "ad_forecast"
    campaigns: list[AdForecastItem] = Field(default_factory=list)
    total_forecast_spend_7d: float = Field(default=0, alias="totalForecastSpend7d")


class DraftActionRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    prediction_kind: PredictionKind = Field(alias="predictionKind")
    entity_id: str | None = Field(default=None, alias="entityId")
    channel: str | None = None
    override_label: str | None = Field(default=None, alias="overrideLabel")


class DraftActionResponse(MongoModel):
    proposal_id: str = Field(alias="proposalId")
    label: str
    kind: str
    status: str = "pending"
