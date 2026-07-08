from typing import Literal

from pydantic import Field, model_validator

from app.models.ai_guardrails import GuardrailReport
from app.models.common import MongoModel, ObjectIdStr
from app.models.conversation import Message
from app.models.strategy import StrategyRead

ContentDay = Literal["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
ContentPlatform = Literal["ig", "fb", "wa", "google"]
InsightType = Literal["good", "warn", "act"]


class ContextRetrievalItem(MongoModel):
    """A single retrieved snippet shown in the context-used expander."""

    kind: str = "brain"  # brain | memory | activity | metrics | profile
    title: str = ""
    snippet: str = ""
    relevance: float = 0.0
    source_id: str | None = Field(default=None, alias="sourceId")


class ContextUsedSummary(MongoModel):
    """Structured client facts injected into AI system prompt — shown in UI."""

    client_id: str | None = Field(default=None, alias="clientId")
    brand_name: str = Field(default="", alias="brandName")
    one_liner: str = Field(default="", alias="oneLiner")
    tone: str = ""
    do_say: list[str] = Field(default_factory=list, alias="doSay")
    dont_say: list[str] = Field(default_factory=list, alias="dontSay")
    offerings: list[str] = Field(default_factory=list)
    usps: list[str] = Field(default_factory=list)
    personas: list[str] = Field(default_factory=list)
    goals: list[str] = Field(default_factory=list)
    priority_channels: list[str] = Field(default_factory=list, alias="priorityChannels")
    asset_descriptions: list[str] = Field(default_factory=list, alias="assetDescriptions")
    retrieval_items: list[ContextRetrievalItem] = Field(default_factory=list, alias="retrievalItems")
    recent_activity: list[str] = Field(default_factory=list, alias="recentActivity")


# --- Chat ---


class ChatRequest(MongoModel):
    conversation_id: str | None = Field(default=None, alias="conversationId")
    message: str = Field(min_length=1, max_length=8000)
    client_id: str | None = Field(default=None, alias="clientId")
    stream: bool = False
    forced_provider: str | None = Field(default=None, alias="forcedProvider")
    attachment_ids: list[str] = Field(default_factory=list, alias="attachmentIds")
    regenerate: bool = False
    edit_resend: bool = Field(default=False, alias="editResend")
    message_index: int | None = Field(default=None, alias="messageIndex")
    mode: Literal["standard", "novaro-only"] = "standard"
    opt_in_full_ai: bool = Field(default=False, alias="optInFullAi")


class ChatResponse(MongoModel):
    conversation_id: str = Field(alias="conversationId")
    reply: str
    messages: list[Message]
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")
    memories_used: list[dict] = Field(default_factory=list, alias="memoriesUsed")
    tools_used: list[str] = Field(default_factory=list, alias="toolsUsed")
    proposed_actions: list[dict] = Field(default_factory=list, alias="proposedActions")


# --- Strategy ---


class BusinessDetails(MongoModel):
    name: str
    industry: str
    type: Literal["service", "product"]
    description: str = ""
    target_audience: str = Field(default="", alias="targetAudience")
    budget_inr: float | None = Field(default=None, alias="budgetInr")


class StrategyRequest(MongoModel):
    client_id: str | None = Field(default=None, alias="clientId")
    business_details: BusinessDetails | None = Field(
        default=None, alias="businessDetails"
    )

    @model_validator(mode="after")
    def require_client_or_business(self) -> StrategyRequest:
        if not self.client_id and not self.business_details:
            raise ValueError("Provide either clientId or businessDetails")
        return self


class StrategyAIResponse(MongoModel):
    strategy: StrategyRead
    plan_markdown: str = Field(alias="planMarkdown")


class StrategyAdaptRequest(MongoModel):
    strategy_id: str = Field(alias="strategyId")


# --- Campaign brief ---


class CampaignBriefRequest(MongoModel):
    goal: str = Field(min_length=3, max_length=2000)
    client_id: str | None = Field(default=None, alias="clientId")


class ChannelBudget(MongoModel):
    channel: str
    budget_inr: float = Field(alias="budgetInr")
    rationale: str = ""


class CampaignBriefResponse(MongoModel):
    name: str
    objective: str
    audience: str
    channels_budget: list[ChannelBudget] = Field(alias="channelsBudget")
    ad_angles: list[str] = Field(alias="adAngles", min_length=3, max_length=3)
    offer: str
    timeline: str
    key_kpi: str = Field(alias="keyKpi")


# --- Content week ---


class ContentWeekRequest(MongoModel):
    client_id: str | None = Field(default=None, alias="clientId")
    business: BusinessDetails | None = None

    @model_validator(mode="after")
    def require_client_or_business(self) -> ContentWeekRequest:
        if not self.client_id and not self.business:
            raise ValueError("Provide either clientId or business")
        return self


class ContentPostPlan(MongoModel):
    platform: ContentPlatform
    idea: str
    caption: str = ""


class ContentDayPlan(MongoModel):
    day: ContentDay
    posts: list[ContentPostPlan]


class ContentWeekResponse(MongoModel):
    week: list[ContentDayPlan]
    saved_count: int = Field(alias="savedCount")


# --- Analyze ---


class AnalyzeRequest(MongoModel):
    client_id: str = Field(alias="clientId")


class AnalyzeAction(MongoModel):
    type: InsightType
    text: str
    priority: int = Field(ge=1, le=5)


class AnalyzeResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    summary: str
    actions: list[AnalyzeAction]
    insight_ids: list[ObjectIdStr] = Field(alias="insightIds")


# --- CRM contact summarize ---


class ContactSummarizeRequest(MongoModel):
    contact_id: str = Field(alias="contactId")


class ContactSummarizeResponse(MongoModel):
    contact_id: str = Field(alias="contactId")
    summary: str
    next_step: str = Field(alias="nextStep")
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


class DealSummarizeRequest(MongoModel):
    deal_id: str = Field(alias="dealId")


class DealSummarizeResponse(MongoModel):
    deal_id: str = Field(alias="dealId")
    summary: str
    next_step: str = Field(alias="nextStep")
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


# --- CRM deals at risk ---


class AtRiskDeal(MongoModel):
    deal_id: str = Field(alias="dealId")
    title: str
    risk: str
    recommendation: str


class DealsAtRiskRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    pipeline_id: str | None = Field(default=None, alias="pipelineId")


class DealsAtRiskResponse(MongoModel):
    client_id: str = Field(alias="clientId")
    summary: str
    at_risk_deals: list[AtRiskDeal] = Field(alias="atRiskDeals")
    actions: list[str] = Field(default_factory=list)
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


# --- Forms / landing page copy ---


class FormCopyRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    form_id: str | None = Field(default=None, alias="formId")
    name: str = ""
    field_labels: list[str] = Field(default_factory=list, alias="fieldLabels")
    context: str = ""


class FormCopyResponse(MongoModel):
    headline: str = ""
    description: str = ""
    field_placeholders: dict[str, str] = Field(default_factory=dict, alias="fieldPlaceholders")
    submit_button: str = Field(default="Submit", alias="submitButton")
    consent_text: str = Field(default="", alias="consentText")
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


class LandingPageCopyRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    page_id: str | None = Field(default=None, alias="pageId")
    name: str = ""
    block_types: list[str] = Field(default_factory=list, alias="blockTypes")
    context: str = ""


class LandingPageCopyResponse(MongoModel):
    blocks: list[dict[str, object]] = Field(default_factory=list)
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


# --- Funnel design ---


class FunnelDesignRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    goal: str = Field(min_length=3, max_length=500)


class FunnelDesignStep(MongoModel):
    id: str
    type: str
    ref: str = ""
    label: str = ""


class FunnelDesignResponse(MongoModel):
    name: str
    steps: list[FunnelDesignStep]
    rationale: str = ""


# --- Email AI ---


class EmailWriteRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    goal: str = ""
    tone: str = "professional"
    blocks: list[dict[str, object]] = Field(default_factory=list)


class EmailWriteResponse(MongoModel):
    subject: str
    blocks: list[dict[str, object]] = Field(default_factory=list)
    html: str = ""
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")
    guardrails: GuardrailReport | None = None


class SubjectLinesRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    context: str = ""
    current_subject: str = Field(default="", alias="currentSubject")


class SubjectLinesResponse(MongoModel):
    variants: list[str] = Field(default_factory=list)
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


# --- Messaging AI ---


class DraftReplyRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    contact_id: str = Field(alias="contactId")
    channel: str = "whatsapp"
    context: str = ""


class DraftReplyResponse(MongoModel):
    reply: str


class WriteBroadcastRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    offer: str
    channel: str = "whatsapp"
    tone: str = "friendly"


class WriteBroadcastResponse(MongoModel):
    body: str
    template_name: str = Field(default="", alias="templateName")
    variables: list[str] = Field(default_factory=list)


# --- Workflow AI ---


class WorkflowBuildRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    goal: str


class WorkflowBuildResponse(MongoModel):
    name: str
    trigger: dict[str, object]
    steps: list[dict[str, object]]
    rationale: str = ""


# --- Social AI ---


class SocialWeekPostsRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    theme: str = ""
    start_date: str = Field(default="", alias="startDate")


class SocialWeekPostItem(MongoModel):
    day: str
    platform: str
    content: str
    scheduled_at: str = Field(default="", alias="scheduledAt")
    account_platforms: list[str] = Field(default_factory=list, alias="accountPlatforms")


class SocialWeekPostsResponse(MongoModel):
    posts: list[SocialWeekPostItem]
    saved_count: int = Field(default=0, alias="savedCount")
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


class SocialReplyCommentRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    comment_body: str = Field(alias="commentBody")
    post_context: str = Field(default="", alias="postContext")
    platform: str = "ig"
    tone: str = "friendly"


class SocialReplyCommentResponse(MongoModel):
    reply: str
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


# --- Content studio AI ---


class StudioGenerateRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    kind: str = "caption"
    topic: str = ""
    context: str = ""
    platform: str = "ig"
    tone: str = ""
    long_form: str = Field(default="", alias="longForm")
    forced_provider: str = Field(default="auto", alias="forcedProvider")


class StudioCompareRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    kind: str = "social_caption"
    topic: str
    context: str = ""
    platform: str = "ig"
    providers: list[str] = Field(default_factory=lambda: ["groq", "gemini", "bedrock"])


class StudioGenerateResponse(MongoModel):
    kind: str
    output: str
    variants: list[str] = Field(default_factory=list)
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")
    model_provider: str = Field(default="", alias="modelProvider")
    model: str = ""
    history_id: str = Field(default="", alias="historyId")
    ai_trace: dict = Field(default_factory=dict, alias="aiTrace")
    recommended_label: str = Field(default="", alias="recommendedLabel")
    recommended_reason: str = Field(default="", alias="recommendedReason")


class StudioQuickEditRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    text: str
    action: str  # shorter | longer | change_tone | translate_hi | translate_gu
    tone: str = ""
    target_lang: str = Field(default="", alias="targetLang")


class StudioQuickEditResponse(MongoModel):
    output: str
    variants: list[str] = Field(default_factory=list)
    model_provider: str = Field(default="", alias="modelProvider")
    model: str = ""
    action: str = ""


class StudioEnhancePromptRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    brief: str
    style: str = ""


class StudioEnhancePromptResponse(MongoModel):
    prompt: str
    negative_prompt: str = Field(default="", alias="negativePrompt")
    model_provider: str = Field(default="", alias="modelProvider")
    model: str = ""


class StudioImageGenerateRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    brief: str = ""
    prompt: str = ""
    width: int = 1024
    height: int = 1024
    aspect_ratio: str = Field(default="", alias="aspectRatio")
    negative_prompt: str = Field(default="", alias="negativePrompt")
    style: str = ""
    seed: int | None = None
    variation_count: int = Field(default=1, alias="variationCount")
    brand_overlay: bool = Field(default=False, alias="brandOverlay")
    skip_enhance: bool = Field(default=False, alias="skipEnhance")
    upscale: bool = False
    premium: bool = Field(default=False, description="HD/premium — routes hero shots to paid models first")


class StudioImageItem(MongoModel):
    asset_id: str = Field(alias="assetId")
    url: str
    thumbnail_url: str = Field(default="", alias="thumbnailUrl")
    caption: str = ""
    alt_text: str = Field(default="", alias="altText")
    seed: int | None = None


class StudioImageGenerateResponse(MongoModel):
    asset_id: str = Field(alias="assetId")
    url: str
    thumbnail_url: str = Field(default="", alias="thumbnailUrl")
    caption: str = ""
    alt_text: str = Field(default="", alias="altText")
    image_prompt: str = Field(default="", alias="imagePrompt")
    negative_prompt: str = Field(default="", alias="negativePrompt")
    image_provider: str = Field(default="", alias="imageProvider")
    provider_attempts: list[dict[str, object]] = Field(default_factory=list, alias="providerAttempts")
    images: list[StudioImageItem] = Field(default_factory=list)
    history_id: str = Field(default="", alias="historyId")
    trace: dict = Field(default_factory=dict)
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


class StudioVideoGenerateRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    prompt: str
    duration: int = Field(default=5, ge=3, le=10)
    aspect_ratio: str = Field(default="16:9", alias="aspectRatio")


class StudioVideoGenerateResponse(MongoModel):
    asset_id: str = Field(alias="assetId")
    url: str
    thumbnail_url: str = Field(default="", alias="thumbnailUrl")
    video_provider: str = Field(default="", alias="videoProvider")
    provider_attempts: list[dict[str, object]] = Field(default_factory=list, alias="providerAttempts")
    history_id: str = Field(default="", alias="historyId")


class StudioSendToRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    destination: str  # email | social | calendar
    content: str
    asset_ids: list[str] = Field(default_factory=list, alias="assetIds")


class StudioBatchRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    topics: list[str]
    platform: str = "ig"


class StudioExportTextRequest(MongoModel):
    content: str
    fmt: str = "txt"


class StudioTemplateSaveRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    name: str
    kind: str
    settings: dict[str, object] = Field(default_factory=dict)


class StudioZipRequest(MongoModel):
    asset_ids: list[str] = Field(default_factory=list, alias="assetIds")
    fmt: str = Field(default="png", pattern="^(png|jpg|webp)$")


# --- SEO AI ---


class SuggestKeywordsRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    seed: str = ""
    locale: str = "Ahmedabad, Gujarat"


class SuggestKeywordsResponse(MongoModel):
    keywords: list[dict[str, object]]
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


class GbpPostWriteRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    topic: str = ""
    offer: str = ""
    tone: str = "friendly"


class GbpPostWriteResponse(MongoModel):
    summary: str
    call_to_action: str = Field(default="LEARN_MORE", alias="callToAction")
    variants: list[str] = Field(default_factory=list)
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


# --- Ads AI ---


class AdsOptimizeRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    focus: str = "roas"


class AdsOptimizeProposal(MongoModel):
    kind: str = "shift"
    target_type: str = Field(default="ad_set", alias="targetType")
    target_id: str = Field(default="", alias="targetId")
    text: str = ""
    payload: dict[str, object] = Field(default_factory=dict)


class AdsOptimizeResponse(MongoModel):
    summary: str
    proposals: list[AdsOptimizeProposal]
    insight_ids: list[str] = Field(default_factory=list, alias="insightIds")
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


class MonthlySummaryRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    range: str = "30d"


class MonthlySummaryResponse(MongoModel):
    summary: str
    highlights: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class ReviewReplyDraftRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    review_id: str = Field(alias="reviewId")


class ReviewReplyDraftResponse(MongoModel):
    reply: str


# --- Translation ---


class TranslateRequest(MongoModel):
    client_id: str | None = Field(default=None, alias="clientId")
    text: str
    source_lang: str = Field(default="en", alias="sourceLang")
    target_lang: str = Field(default="hi", alias="targetLang")
    claude_check: bool = Field(default=False, alias="claudeCheck")


class TranslateResponse(MongoModel):
    translated: str
    source_lang: str = Field(alias="sourceLang")
    target_lang: str = Field(alias="targetLang")
    trace: dict = Field(default_factory=dict)


# --- Transcribe ---


class TranscribeResponse(MongoModel):
    text: str
    language: str = "en"
    provider: str = ""
    summary: str = ""
    activity: dict = Field(default_factory=dict)
    trace: dict = Field(default_factory=dict)


# --- Smart search / ask-your-data ---


class DataQueryRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    question: str


class DataQueryResponse(MongoModel):
    answer: str
    trace: dict = Field(default_factory=dict)
    context_used: ContextUsedSummary | None = Field(default=None, alias="contextUsed")


# --- Utility AI (free-only helpers) ---


class AltTextRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    description: str = ""
    asset_id: str | None = Field(default=None, alias="assetId")


class AltTextResponse(MongoModel):
    alt_text: str = Field(alias="altText")
    tags: list[str] = Field(default_factory=list)


class TagSuggestRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    content: str = ""
    context: str = ""


class TagSuggestResponse(MongoModel):
    tags: list[str] = Field(default_factory=list)


class SentimentRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    text: str


class SentimentResponse(MongoModel):
    sentiment: str
    score: float = 0.0
    summary: str = ""


class IntentRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    text: str
    channel: str = "whatsapp"


class IntentResponse(MongoModel):
    intent: str
    confidence: float = 0.0
    suggested_action: str = Field(default="", alias="suggestedAction")


class ExtractRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    text: str
    schema_hint: str = Field(default="", alias="schemaHint")


class ExtractResponse(MongoModel):
    fields: dict[str, object] = Field(default_factory=dict)


class LeadScoreRationaleRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    contact_id: str = Field(alias="contactId")


class LeadScoreRationaleResponse(MongoModel):
    rationale: str
    factors: list[str] = Field(default_factory=list)
