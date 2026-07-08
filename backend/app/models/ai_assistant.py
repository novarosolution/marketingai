"""Models for AI operations assistant, briefings, and action proposals."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

ProposalStatus = Literal["pending", "approved", "rejected", "executed", "cancelled"]
ProposalRisk = Literal["draft", "send", "spend"]


class AssistantCommandRequest(MongoModel):
    message: str = Field(min_length=1, max_length=8000)
    client_id: str | None = Field(default=None, alias="clientId")
    conversation_id: str | None = Field(default=None, alias="conversationId")


class ProposedActionSummary(MongoModel):
    id: str = Field(alias="_id")
    kind: str
    label: str
    risk: ProposalRisk = "draft"
    status: ProposalStatus = "pending"


class AssistantCommandResponse(MongoModel):
    conversation_id: str = Field(alias="conversationId")
    reply: str
    proposed_actions: list[ProposedActionSummary] = Field(
        default_factory=list, alias="proposedActions"
    )
    tools_used: list[str] = Field(default_factory=list, alias="toolsUsed")


class BriefingPriority(MongoModel):
    rank: int = 1
    title: str
    detail: str
    type: Literal["good", "warn", "act"] = "act"


class BriefingPlanB(MongoModel):
    trigger: str
    action: str
    expected_impact: str = Field(default="", alias="expectedImpact")


class BriefingRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    briefing_date: date = Field(alias="briefingDate")
    summary: str
    priorities: list[BriefingPriority] = Field(default_factory=list)
    plan_b: BriefingPlanB | None = Field(default=None, alias="planB")
    insight_ids: list[str] = Field(default_factory=list, alias="insightIds")
    proposal_ids: list[str] = Field(default_factory=list, alias="proposalIds")
    context_used: dict | None = Field(default=None, alias="contextUsed")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class BriefingGenerateRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    force: bool = False


class AIProposalAction(MongoModel):
    kind: str
    label: str
    risk: ProposalRisk = "draft"
    payload: dict[str, Any] = Field(default_factory=dict)
    requires_confirm: bool = Field(default=False, alias="requiresConfirm")


class AIProposalRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    source: str = "assistant"
    action: AIProposalAction
    status: ProposalStatus = "pending"
    created_by: ObjectIdStr = Field(alias="createdBy")
    created_by_name: str = Field(default="", alias="createdByName")
    reviewed_by: str = Field(default="", alias="reviewedBy")
    reviewed_at: datetime | None = Field(default=None, alias="reviewedAt")
    review_note: str = Field(default="", alias="reviewNote")
    executed_at: datetime | None = Field(default=None, alias="executedAt")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class ProposalReviewNote(MongoModel):
    note: str = ""


class ProposalExecuteRequest(MongoModel):
    confirm: bool = False
