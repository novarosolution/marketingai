"""Team AI cascade settings and usage models."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.models.common import MongoModel
from app.services.ai_features import FEATURE_REGISTRY
from app.services.ai_providers.registry import default_free_text_provider_order

CascadeMode = Literal["draft+finalize", "claude-only", "free-only"]
AITonePreset = Literal["balanced", "sharp", "warm", "formal"]

DEFAULT_FEATURE_MODES: dict[str, CascadeMode] = {
    spec.key: spec.default_mode  # type: ignore[misc]
    for spec in FEATURE_REGISTRY
}


class AISettings(MongoModel):
    """Stored on teams.aiSettings."""

    monthly_claude_token_budget: int = Field(default=500_000, alias="monthlyClaudeTokenBudget")
    budget_prefers_free_threshold_pct: float = Field(
        default=80.0, alias="budgetPrefersFreeThresholdPct"
    )
    feature_modes: dict[str, CascadeMode] = Field(
        default_factory=lambda: dict(DEFAULT_FEATURE_MODES),
        alias="featureModes",
    )
    free_text_provider_order: list[str] = Field(
        default_factory=default_free_text_provider_order,
        alias="freeTextProviderOrder",
    )
    feature_provider_overrides: dict[str, str] = Field(
        default_factory=dict,
        alias="featureProviderOverrides",
    )
    guardrails_enabled: bool = Field(default=True, alias="guardrailsEnabled")
    guardrail_features: dict[str, dict] = Field(
        default_factory=dict,
        alias="guardrailFeatures",
    )
    ai_tone: AITonePreset = Field(default="balanced", alias="aiTone")


class AISettingsUpdate(MongoModel):
    monthly_claude_token_budget: int | None = Field(default=None, alias="monthlyClaudeTokenBudget")
    budget_prefers_free_threshold_pct: float | None = Field(
        default=None, alias="budgetPrefersFreeThresholdPct"
    )
    feature_modes: dict[str, CascadeMode] | None = Field(default=None, alias="featureModes")
    feature_provider_overrides: dict[str, str] | None = Field(
        default=None, alias="featureProviderOverrides"
    )
    guardrails_enabled: bool | None = Field(default=None, alias="guardrailsEnabled")
    guardrail_features: dict[str, dict] | None = Field(default=None, alias="guardrailFeatures")
    ai_tone: AITonePreset | None = Field(default=None, alias="aiTone")


class GuardrailSettingsUpdate(MongoModel):
    guardrails_enabled: bool | None = Field(default=None, alias="guardrailsEnabled")
    guardrail_features: dict[str, dict] | None = Field(default=None, alias="guardrailFeatures")


class AIProviderStatus(MongoModel):
    provider: str
    type: str
    status: str


class AIModelUsageEntry(MongoModel):
    feature: str
    mode: str
    provider: str
    model: str
    input_tokens: int = Field(default=0, alias="inputTokens")
    output_tokens: int = Field(default=0, alias="outputTokens")
    cached: bool = False
    stage: str = "final"  # draft | finalize | final | image_prompt | image_caption
    at: str


class AIUsageSummary(MongoModel):
    month: str
    total_calls: int = Field(alias="totalCalls")
    claude_tokens: int = Field(alias="claudeTokens")
    free_tokens: int = Field(alias="freeTokens")
    estimated_savings_inr: float = Field(alias="estimatedSavingsInr")
    by_provider: list[dict] = Field(default_factory=list, alias="byProvider")
    by_feature: list[dict] = Field(default_factory=list, alias="byFeature")
    budget_used_pct: float = Field(alias="budgetUsedPct")
    monthly_claude_token_budget: int = Field(alias="monthlyClaudeTokenBudget")


class CascadeTrace(MongoModel):
    """Full transparency trace returned with AI outputs."""

    feature: str = ""
    mode: str = ""
    draft_provider: str | None = Field(default=None, alias="draftProvider")
    draft_model: str | None = Field(default=None, alias="draftModel")
    final_provider: str | None = Field(default=None, alias="finalProvider")
    final_model: str | None = Field(default=None, alias="finalModel")
    cached: bool = False
    latency_ms: int = Field(default=0, alias="latencyMs")
    chain: list[dict[str, object]] = Field(default_factory=list)
    substitutions: list[str] = Field(default_factory=list)
    forced_provider: str | None = Field(default=None, alias="forcedProvider")
    recommended_label: str = Field(default="", alias="recommendedLabel")
    recommended_reason: str = Field(default="", alias="recommendedReason")


class AITaskRecommendation(MongoModel):
    feature: str
    recommended_label: str = Field(alias="recommendedLabel")
    recommended_reason: str = Field(alias="recommendedReason")
    default_mode: CascadeMode = Field(alias="defaultMode")
    draft_providers: list[str] = Field(default_factory=list, alias="draftProviders")


class AICompareTextRequest(MongoModel):
    client_id: str | None = Field(default=None, alias="clientId")
    prompt: str
    system: str = ""
    providers: list[str] = Field(default_factory=lambda: ["groq", "gemini", "bedrock"])
    feature: str = "compare"
    max_tokens: int = Field(default=1200, alias="maxTokens")


class AICompareResultItem(MongoModel):
    provider: str
    model: str = ""
    provider_label: str = Field(default="", alias="providerLabel")
    output: str = ""
    latency_ms: int = Field(default=0, alias="latencyMs")
    ok: bool = True
    error: str | None = None
    image_base64: str = Field(default="", alias="imageBase64")
    mime_type: str = Field(default="", alias="mimeType")


class AICompareTextResponse(MongoModel):
    results: list[AICompareResultItem]
    feature: str = "compare"
    mode: str = "compare"


class AIMergeRequest(MongoModel):
    client_id: str | None = Field(default=None, alias="clientId")
    prompt: str
    system: str = ""
    drafts: list[dict[str, str]]
    feature: str = "compare"


class AIMergeResponse(MongoModel):
    output: str
    merged_by: str = Field(alias="mergedBy")
    merged_model: str = Field(default="", alias="mergedModel")
    latency_ms: int = Field(default=0, alias="latencyMs")
    mode: str = "merged"
    source_providers: list[str] = Field(default_factory=list, alias="sourceProviders")
    trace: dict = Field(default_factory=dict)


class AICompareImageRequest(MongoModel):
    prompt: str
    providers: list[str] = Field(default_factory=lambda: ["pollinations", "bedrock"])
    width: int = 512
    height: int = 512


class AIProviderOverrideUpdate(MongoModel):
    feature: str
    provider: str  # 'auto' or provider id


class AIFeatureModeEntry(MongoModel):
    """One row in the Settings feature routing map."""

    key: str
    label: str
    category: str
    default_mode: CascadeMode = Field(alias="defaultMode")
    assigned_mode: CascadeMode = Field(alias="assignedMode")
    mode_label: str = Field(alias="modeLabel")
    endpoint: str = ""
    description: str = ""
    recommended_label: str = Field(default="", alias="recommendedLabel")
    recommended_reason: str = Field(default="", alias="recommendedReason")
    assigned_provider: str = Field(default="auto", alias="assignedProvider")
