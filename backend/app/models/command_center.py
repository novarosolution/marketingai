"""Daily AI command center — morning briefing, attention queue, status."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.models.common import MongoModel, ObjectIdStr, utc_now

AttentionKind = Literal[
    "proposal",
    "deal_risk",
    "invoice",
    "message",
    "appointment",
    "task",
    "review",
    "opportunity",
]
ActionType = Literal["approve", "open", "draft_reply", "reschedule", "draft_action", "snooze", "dismiss"]


class MorningAction(MongoModel):
    rank: int = 1
    title: str
    detail: str = ""
    client_id: str | None = Field(default=None, alias="clientId")
    client_name: str = Field(default="", alias="clientName")
    href: str = ""

    @field_validator("client_name", mode="before")
    @classmethod
    def _coerce_client_name(cls, v: object) -> str:
        return "" if v is None else str(v)


class MorningBriefing(MongoModel):
    greeting: str = ""
    summary: str = ""
    wins: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    top_actions: list[MorningAction] = Field(default_factory=list, alias="topActions")
    briefing_date: str = Field(default="", alias="briefingDate")
    generated_at: datetime | None = Field(default=None, alias="generatedAt")
    refreshed: bool = False


class AttentionItem(MongoModel):
    id: str
    kind: AttentionKind
    priority: int = Field(ge=1, le=100)
    client_id: str = Field(alias="clientId")
    client_name: str = Field(alias="clientName")
    title: str
    reason: str = ""
    action_type: ActionType = Field(alias="actionType")
    action_href: str = Field(default="", alias="actionHref")
    action_label: str = Field(default="Open", alias="actionLabel")
    proposal_id: str | None = Field(default=None, alias="proposalId")
    opportunity_id: str | None = Field(default=None, alias="opportunityId")
    deal_id: str | None = Field(default=None, alias="dealId")
    snoozed: bool = False
    dismissed: bool = False


class ProactiveSuggestion(MongoModel):
    id: str
    client_id: str = Field(alias="clientId")
    client_name: str = Field(alias="clientName")
    title: str
    reasoning: str = ""
    kind: str = ""
    action_label: str = Field(default="Draft action", alias="actionLabel")
    opportunity_id: str | None = Field(default=None, alias="opportunityId")
    proposal_id: str | None = Field(default=None, alias="proposalId")


class ClientHealthChip(MongoModel):
    client_id: str = Field(alias="clientId")
    client_name: str = Field(alias="clientName")
    health_score: int = Field(alias="healthScore")
    rag: Literal["green", "amber", "red"] = "amber"
    leads_delta: float | None = Field(default=None, alias="leadsDelta")


class StatusKpi(MongoModel):
    label: str
    value: str
    delta: float | None = None
    trend: Literal["up", "down", "flat"] = "flat"


class ScheduledItem(MongoModel):
    client_id: str = Field(alias="clientId")
    client_name: str = Field(alias="clientName")
    title: str
    channel: str = ""
    scheduled_at: str = Field(default="", alias="scheduledAt")


class CommandCenterLayout(MongoModel):
    card_order: list[str] = Field(
        default_factory=lambda: ["briefing", "attention", "suggestions", "status"],
        alias="cardOrder",
    )
    hidden_cards: list[str] = Field(default_factory=list, alias="hiddenCards")
    dismissed_ids: list[str] = Field(default_factory=list, alias="dismissedIds")
    snoozed_until: dict[str, str] = Field(default_factory=dict, alias="snoozedUntil")


class CommandCenterResponse(MongoModel):
    briefing: MorningBriefing
    attention: list[AttentionItem]
    suggestions: list[ProactiveSuggestion]
    kpis: list[StatusKpi]
    client_health: list[ClientHealthChip] = Field(default_factory=list, alias="clientHealth")
    scheduled_today: list[ScheduledItem] = Field(default_factory=list, alias="scheduledToday")
    layout: CommandCenterLayout
    role: str = "member"
    client_count: int = Field(default=0, alias="clientCount")
    generated_at: datetime = Field(default_factory=utc_now, alias="generatedAt")


class CommandCenterLayoutPatch(MongoModel):
    card_order: list[str] | None = Field(default=None, alias="cardOrder")
    hidden_cards: list[str] | None = Field(default=None, alias="hiddenCards")
    dismiss_item_id: str | None = Field(default=None, alias="dismissItemId")
    snooze_item_id: str | None = Field(default=None, alias="snoozeItemId")
    snooze_until: str | None = Field(default=None, alias="snoozeUntil")


class AttentionActionRequest(MongoModel):
    action: ActionType
    proposal_id: str | None = Field(default=None, alias="proposalId")
    opportunity_id: str | None = Field(default=None, alias="opportunityId")
