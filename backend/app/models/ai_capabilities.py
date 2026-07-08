"""AI options catalog API models."""

from __future__ import annotations

from pydantic import Field

from app.models.common import MongoModel


class AIProviderOption(MongoModel):
    id: str
    label: str
    kind: str  # text | image
    tier: str  # free | premium
    status: str  # LIVE | MOCK
    env_keys: list[str] = Field(alias="envKeys")
    model_env: str | None = Field(default=None, alias="modelEnv")
    current_model: str | None = Field(default=None, alias="currentModel")
    default_model: str | None = Field(default=None, alias="defaultModel")
    dashboard_url: str | None = Field(default=None, alias="dashboardUrl")
    keyless: bool = False
    powers: list[str] = Field(default_factory=list)


class AICreationType(MongoModel):
    id: str
    label: str
    description: str
    example: str
    capability_count: int = Field(alias="capabilityCount")


class AICapabilityItem(MongoModel):
    id: str
    label: str
    creation_kind: str = Field(alias="creationKind")
    category: str
    default_mode: str = Field(alias="defaultMode")
    mode_label: str = Field(alias="modeLabel")
    endpoint: str
    method: str = "POST"
    description: str = ""


class AIOptionsCatalog(MongoModel):
    providers: list[AIProviderOption]
    creation_types: list[AICreationType] = Field(alias="creationTypes")
    capabilities: list[AICapabilityItem]
    env_checklist: list[dict[str, str]] = Field(alias="envChecklist")
    summary: dict[str, int | str]
