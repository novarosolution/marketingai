"""AI output quality guardrails — estimates and flags, never auto-publish."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.models.common import MongoModel

GuardrailCheckKind = Literal["fact_check", "brand_safety", "hallucination", "compliance"]
GuardrailSeverity = Literal["warn", "block"]
ContentType = Literal["generic", "email", "social", "sms", "ads"]


class GuardrailChecksConfig(MongoModel):
    fact_check: bool = Field(default=True, alias="factCheck")
    brand_safety: bool = Field(default=True, alias="brandSafety")
    hallucination: bool = Field(default=True, alias="hallucination")
    compliance: bool = Field(default=True, alias="compliance")


class GuardrailFeatureConfig(MongoModel):
    enabled: bool = True
    checks: GuardrailChecksConfig = Field(default_factory=GuardrailChecksConfig)


DEFAULT_GUARDRAIL_CHECKS = GuardrailChecksConfig()


class GuardrailIssue(MongoModel):
    kind: GuardrailCheckKind
    severity: GuardrailSeverity = "warn"
    message: str
    fix_hint: str = Field(default="", alias="fixHint")
    excerpt: str = ""


class GuardrailReport(MongoModel):
    passed: bool
    is_estimate: bool = Field(default=True, alias="isEstimate")
    requires_review: bool = Field(default=False, alias="requiresReview")
    issues: list[GuardrailIssue] = Field(default_factory=list)
    checks_run: list[GuardrailCheckKind] = Field(default_factory=list, alias="checksRun")
    summary: str = ""


class GuardrailCheckRequest(MongoModel):
    text: str = Field(min_length=1, max_length=50000)
    feature: str = "generic"
    client_id: str | None = Field(default=None, alias="clientId")
    content_type: ContentType = Field(default="generic", alias="contentType")


class GuardrailFixRequest(MongoModel):
    text: str = Field(min_length=1, max_length=50000)
    feature: str = "generic"
    client_id: str | None = Field(default=None, alias="clientId")
    content_type: ContentType = Field(default="generic", alias="contentType")
    issues: list[GuardrailIssue] = Field(default_factory=list)
    original_prompt: str = Field(default="", alias="originalPrompt")
    original_system: str = Field(default="", alias="originalSystem")


class GuardrailFixResponse(MongoModel):
    text: str
    guardrails: GuardrailReport
    approval_note: str = Field(
        default="Review fixed draft before sending or publishing.",
        alias="approvalNote",
    )
