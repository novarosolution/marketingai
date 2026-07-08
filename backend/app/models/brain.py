"""Novaro Brain — interaction log, knowledge entries, web cache."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, utc_now

QualitySignal = Literal["accepted", "edited", "rejected", "pending"]
UserAction = Literal["accepted", "edited", "rejected", "discarded", "variant_chosen", "none"]
BrainRoute = Literal["brain", "web_free", "premium", "free"]
KnowledgeStatus = Literal["approved", "pending", "deleted"]
KnowledgeKind = Literal["qa", "marketing", "web", "brand", "document"]


class BrainSource(MongoModel):
    type: str = "qa"
    entry_id: str = Field(default="", alias="entryId")
    title: str = ""
    url: str = ""


class BrainKnowledgeEntry(MongoModel):
    team_id: str = Field(alias="teamId")
    client_id: str | None = Field(default=None, alias="clientId")
    kind: KnowledgeKind = "qa"
    task_type: str = Field(default="generic", alias="taskType")
    question: str
    answer: str
    quality: QualitySignal = "pending"
    status: KnowledgeStatus = "approved"
    embedding: list[float] = Field(default_factory=list)
    sources: list[dict] = Field(default_factory=list)
    reuse_count: int = Field(default=0, alias="reuseCount")
    score: float = 1.0
    tags: list[str] = Field(default_factory=list)
    created_at: object = Field(default_factory=utc_now, alias="createdAt")
    updated_at: object = Field(default_factory=utc_now, alias="updatedAt")


class BrainInteraction(MongoModel):
    team_id: str = Field(alias="teamId")
    client_id: str | None = Field(default=None, alias="clientId")
    user_id: str | None = Field(default=None, alias="userId")
    feature: str = "generic"
    prompt: str
    response: str = ""
    edited_response: str = Field(default="", alias="editedResponse")
    user_action: UserAction = Field(default="none", alias="userAction")
    route: BrainRoute = "premium"
    provider: str = ""
    model: str = ""
    mode: str = ""
    latency_ms: int = Field(default=0, alias="latencyMs")
    brain_confidence: float | None = Field(default=None, alias="brainConfidence")
    brain_sources: list[dict] = Field(default_factory=list, alias="brainSources")
    knowledge_id: str | None = Field(default=None, alias="knowledgeId")
    external_call: bool = Field(default=True, alias="externalCall")
    created_at: object = Field(default_factory=utc_now, alias="createdAt")


class BrainFeedbackRequest(MongoModel):
    interaction_id: str | None = Field(default=None, alias="interactionId")
    action: UserAction
    edited_response: str | None = Field(default=None, alias="editedResponse")
    variant_provider: str | None = Field(default=None, alias="variantProvider")
    reject_reason: str | None = Field(default=None, alias="rejectReason")
    star_rating: int | None = Field(default=None, alias="starRating", ge=1, le=5)
    # Fallback when trace lacks interaction id — creates/links interaction on submit
    prompt: str | None = None
    response: str | None = None
    feature: str | None = None
    client_id: str | None = Field(default=None, alias="clientId")
    provider: str | None = None
    model: str | None = None
    mode: str | None = None
    knowledge_id: str | None = Field(default=None, alias="knowledgeId")


class BrainAcceptanceRate(MongoModel):
    feature: str
    provider: str
    model: str = ""
    accepted: int = 0
    rejected: int = 0
    edited: int = 0
    total: int = 0
    acceptance_rate: float = Field(default=0.0, alias="acceptanceRate")


class BrainKnowledgeUpdate(MongoModel):
    answer: str | None = None
    status: KnowledgeStatus | None = None
    quality: QualitySignal | None = None
    verified: bool | None = None
    pinned: bool | None = None
    exclude_from_auto: bool | None = Field(default=None, alias="excludeFromAuto")


class BrainEditEntryRequest(MongoModel):
    question: str | None = None
    answer: str | None = None
    verified: bool | None = None
    pinned: bool | None = None
    exclude_from_auto: bool | None = Field(default=None, alias="excludeFromAuto")
    note: str | None = None


class BrainCreateKnowledgeRequest(MongoModel):
    question: str = Field(min_length=5)
    answer: str = Field(min_length=5)
    kind: KnowledgeKind = "brand"
    task_type: str = Field(default="generic", alias="taskType")
    client_id: str | None = Field(default=None, alias="clientId")
    tags: list[str] = Field(default_factory=list)


class BrainBulkActionRequest(MongoModel):
    entry_ids: list[str] = Field(alias="entryIds", min_length=1)
    action: Literal["approve", "delete", "re_embed", "set_scope"]
    client_id: str | None = Field(default=None, alias="clientId")


class BrainMergeRequest(MongoModel):
    keep_id: str = Field(alias="keepId")
    merge_id: str = Field(alias="mergeId")


class BrainImportRequest(MongoModel):
    text: str = Field(min_length=20)
    client_id: str | None = Field(default=None, alias="clientId")
    kind: KnowledgeKind = "brand"
    task_type: str = Field(default="generic", alias="taskType")
    title: str = Field(default="Pasted document")
    scope: Literal["global", "client"] = "global"
    document_date: str | None = Field(default=None, alias="documentDate")


class BrainDocumentRead(MongoModel):
    id: str = Field(alias="_id")
    filename: str
    mime_type: str = Field(default="", alias="mimeType")
    file_size: int = Field(default=0, alias="fileSize")
    source_type: str = Field(default="document", alias="sourceType")
    scope: Literal["global", "client"] = "global"
    client_id: str | None = Field(default=None, alias="clientId")
    chunk_count: int = Field(default=0, alias="chunkCount")
    document_date: str | None = Field(default=None, alias="documentDate")
    status: str = "indexed"
    exclude_from_rag: bool = Field(default=False, alias="excludeFromRag")
    ingested_at: str | None = Field(default=None, alias="ingestedAt")
    reindexed_at: str | None = Field(default=None, alias="reindexedAt")
    deduplicated: bool = False


class BrainDocumentScopeUpdate(MongoModel):
    scope: Literal["global", "client"] | None = None
    client_id: str | None = Field(default=None, alias="clientId")
    exclude_from_rag: bool | None = Field(default=None, alias="excludeFromRag")


class BrainSettings(MongoModel):
    confidence_threshold: float = Field(default=0.78, alias="confidenceThreshold")
    auto_answer_features: list[str] = Field(default_factory=list, alias="autoAnswerFeatures")
    brain_enabled: bool = Field(default=True, alias="brainEnabled")


class BrainSettingsUpdate(MongoModel):
    confidence_threshold: float | None = Field(default=None, alias="confidenceThreshold")
    auto_answer_features: list[str] | None = Field(default=None, alias="autoAnswerFeatures")


class BrainStats(MongoModel):
    total_interactions: int = Field(default=0, alias="totalInteractions")
    brain_answered: int = Field(default=0, alias="brainAnswered")
    brain_pct: float = Field(default=0.0, alias="brainPct")
    external_calls_saved: int = Field(default=0, alias="externalCallsSaved")
    knowledge_entries: int = Field(default=0, alias="knowledgeEntries")
    avg_confidence: float = Field(default=0.0, alias="avgConfidence")
    feedback_count: int = Field(default=0, alias="feedbackCount")
    avg_acceptance_rate: float = Field(default=0.0, alias="avgAcceptanceRate")


class BrainDashboardStats(BrainStats):
    trend: list[dict] = Field(default_factory=list)
    coverage_by_task: list[dict] = Field(default_factory=list, alias="coverageByTask")
    low_confidence_gaps: list[dict] = Field(default_factory=list, alias="lowConfidenceGaps")
    stale_web_entries: int = Field(default=0, alias="staleWebEntries")
    needs_review: int = Field(default=0, alias="needsReview")
    estimated_savings_inr: float = Field(default=0.0, alias="estimatedSavingsInr")
    external_calls: int = Field(default=0, alias="externalCalls")
    acceptance_rates: list[BrainAcceptanceRate] = Field(default_factory=list, alias="acceptanceRates")


class BrainAnalyticsSummary(MongoModel):
    knowledge_entries: int = Field(alias="knowledgeEntries")
    brain_pct: float = Field(alias="brainPct")
    escalated_pct: float = Field(alias="escalatedPct")
    brain_answered: int = Field(alias="brainAnswered")
    external_escalated: int = Field(alias="externalEscalated")
    external_calls_saved: int = Field(alias="externalCallsSaved")
    external_calls: int = Field(default=0, alias="externalCalls")
    estimated_savings_inr: float = Field(alias="estimatedSavingsInr")
    avg_acceptance_rate: float = Field(alias="avgAcceptanceRate")
    total_interactions: int = Field(alias="totalInteractions")
    feedback_count: int = Field(default=0, alias="feedbackCount")


class BrainAnalyticsTrendPoint(MongoModel):
    date: str
    knowledge_entries: int = Field(alias="knowledgeEntries")
    brain_pct: float = Field(alias="brainPct")
    brain_answered: int = Field(alias="brainAnswered")
    external_escalated: int = Field(alias="externalEscalated")
    external_calls_saved: int = Field(alias="externalCallsSaved")
    total_interactions: int = Field(alias="totalInteractions")
    estimated_savings_inr: float = Field(alias="estimatedSavingsInr")


class BrainAnalyticsLatencyRow(MongoModel):
    source: str
    route: str = ""
    avg_latency_ms: float = Field(alias="avgLatencyMs")
    count: int = 0


class BrainAnalyticsGap(MongoModel):
    feature: str
    escalations: int = 0
    escalation_pct: float = Field(default=0.0, alias="escalationPct")


class BrainAnalyticsClientRow(MongoModel):
    client_id: str | None = Field(default=None, alias="clientId")
    client_name: str = Field(alias="clientName")
    interactions: int = 0
    brain_pct: float = Field(alias="brainPct")
    knowledge_entries: int = Field(alias="knowledgeEntries")
    estimated_savings_inr: float = Field(alias="estimatedSavingsInr")


class BrainAnalyticsResponse(MongoModel):
    range: str = "30d"
    date_from: str = Field(alias="dateFrom")
    date_to: str = Field(alias="dateTo")
    client_id: str | None = Field(default=None, alias="clientId")
    summary: BrainAnalyticsSummary
    trend: list[BrainAnalyticsTrendPoint] = Field(default_factory=list)
    acceptance_by_feature: list[BrainAcceptanceRate] = Field(default_factory=list, alias="acceptanceByFeature")
    acceptance_by_model: list[BrainAcceptanceRate] = Field(default_factory=list, alias="acceptanceByModel")
    latency_by_source: list[BrainAnalyticsLatencyRow] = Field(default_factory=list, alias="latencyBySource")
    knowledge_gaps: list[BrainAnalyticsGap] = Field(default_factory=list, alias="knowledgeGaps")
    by_client: list[BrainAnalyticsClientRow] = Field(default_factory=list, alias="byClient")
