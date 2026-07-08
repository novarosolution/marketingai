"""Versioned AI prompt templates, A/B tests, and auto-improve proposals."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.models.common import MongoModel

PromptVersionStatus = Literal[
    "draft",
    "pending_review",
    "live",
    "retired",
    "ab_challenger",
]

ABTestStatus = Literal["running", "ready_to_promote", "completed", "cancelled"]


class PromptVersionStats(MongoModel):
    total: int = 0
    accepted: int = 0
    edited: int = 0
    rejected: int = 0
    acceptance_rate: float = Field(default=0.0, alias="acceptanceRate")
    edit_rate: float = Field(default=0.0, alias="editRate")


class AIPromptVersionRead(MongoModel):
    id: str = Field(alias="_id")
    feature: str
    version: int
    label: str = ""
    template: str
    status: PromptVersionStatus
    stats: PromptVersionStats = Field(default_factory=PromptVersionStats)
    parent_version_id: str | None = Field(default=None, alias="parentVersionId")
    improvement_notes: str = Field(default="", alias="improvementNotes")
    created_at: str = Field(alias="createdAt")
    approved_at: str | None = Field(default=None, alias="approvedAt")
    approved_by_name: str = Field(default="", alias="approvedByName")


class AIPromptABTestRead(MongoModel):
    id: str = Field(alias="_id")
    feature: str
    status: ABTestStatus
    control_version_id: str = Field(alias="controlVersionId")
    challenger_version_id: str = Field(alias="challengerVersionId")
    control_stats: PromptVersionStats = Field(default_factory=PromptVersionStats, alias="controlStats")
    challenger_stats: PromptVersionStats = Field(
        default_factory=PromptVersionStats, alias="challengerStats"
    )
    winner: str | None = None  # control | challenger
    started_at: str = Field(alias="startedAt")
    ended_at: str | None = Field(default=None, alias="endedAt")
    min_samples_per_variant: int = Field(default=6, alias="minSamplesPerVariant")


class AIPromptFeatureSummary(MongoModel):
    feature: str
    feature_label: str = Field(alias="featureLabel")
    live_version: AIPromptVersionRead | None = Field(default=None, alias="liveVersion")
    versions: list[AIPromptVersionRead] = Field(default_factory=list)
    active_ab_test: AIPromptABTestRead | None = Field(default=None, alias="activeAbTest")


class AIPromptDashboard(MongoModel):
    features: list[AIPromptFeatureSummary] = Field(default_factory=list)
    low_acceptance_threshold: float = Field(default=0.55, alias="lowAcceptanceThreshold")


class ApprovePromptVersionRequest(MongoModel):
    start_ab_test: bool = Field(default=True, alias="startAbTest")
    notes: str = ""


class PromoteABWinnerRequest(MongoModel):
    winner: Literal["control", "challenger"]


class AutoImproveResult(MongoModel):
    feature: str
    proposed_version_id: str | None = Field(default=None, alias="proposedVersionId")
    skipped: bool = False
    reason: str = ""
