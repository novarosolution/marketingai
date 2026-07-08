"""Growth opportunity — weekly AI-surfaced client moves."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

OpportunityKind = Literal[
    "untapped_channel",
    "upsell",
    "cross_sell",
    "paused_campaign",
    "reviews_to_chase",
    "cold_leads",
]
OpportunityStatus = Literal["open", "drafted", "dismissed"]


class OpportunityDraftAction(MongoModel):
    kind: str = ""
    label: str = ""
    payload: dict = Field(default_factory=dict)


class GrowthOpportunityBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    week_of: str = Field(alias="weekOf")
    kind: OpportunityKind
    title: str
    reasoning: str = ""
    recommendation: str = ""
    priority: int = Field(default=3, ge=1, le=5)
    status: OpportunityStatus = "open"
    signals: list[str] = Field(default_factory=list)
    draft_action: OpportunityDraftAction = Field(
        default_factory=OpportunityDraftAction, alias="draftAction"
    )
    proposal_id: str | None = Field(default=None, alias="proposalId")
    scan_id: str = Field(default="", alias="scanId")


class GrowthOpportunityRead(GrowthOpportunityBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(default_factory=utc_now, alias="createdAt")


class OpportunityScanResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    week_of: str = Field(alias="weekOf")
    scan_id: str = Field(alias="scanId")
    opportunities: list[GrowthOpportunityRead]
    trace: dict = Field(default_factory=dict)
    context_used: dict | None = Field(default=None, alias="contextUsed")


class OpportunityDraftActionResponse(MongoModel):
    opportunity_id: str = Field(alias="opportunityId")
    proposal_id: str = Field(alias="proposalId")
    proposal_label: str = Field(alias="proposalLabel")
