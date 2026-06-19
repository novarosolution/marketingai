from typing import Literal

from pydantic import Field, model_validator

from app.models.common import MongoModel, ObjectIdStr
from app.models.conversation import Message
from app.models.strategy import StrategyRead

ContentDay = Literal["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
ContentPlatform = Literal["ig", "fb", "wa", "google"]
InsightType = Literal["good", "warn", "act"]


# --- Chat ---


class ChatRequest(MongoModel):
    conversation_id: str | None = Field(default=None, alias="conversationId")
    message: str = Field(min_length=1, max_length=8000)
    client_id: str | None = Field(default=None, alias="clientId")
    stream: bool = False


class ChatResponse(MongoModel):
    conversation_id: str = Field(alias="conversationId")
    reply: str
    messages: list[Message]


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


class LandingPageCopyRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    page_id: str | None = Field(default=None, alias="pageId")
    name: str = ""
    block_types: list[str] = Field(default_factory=list, alias="blockTypes")
    context: str = ""


class LandingPageCopyResponse(MongoModel):
    blocks: list[dict[str, object]] = Field(default_factory=list)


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


class SubjectLinesRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    context: str = ""
    current_subject: str = Field(default="", alias="currentSubject")


class SubjectLinesResponse(MongoModel):
    variants: list[str] = Field(default_factory=list)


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


class SocialReplyCommentRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    comment_body: str = Field(alias="commentBody")
    post_context: str = Field(default="", alias="postContext")
    platform: str = "ig"
    tone: str = "friendly"


class SocialReplyCommentResponse(MongoModel):
    reply: str


# --- Content studio AI ---


class StudioGenerateRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    kind: str = "caption"
    topic: str = ""
    context: str = ""
    platform: str = "ig"
    tone: str = ""
    long_form: str = Field(default="", alias="longForm")


class StudioGenerateResponse(MongoModel):
    kind: str
    output: str
    variants: list[str] = Field(default_factory=list)


# --- SEO AI ---


class SuggestKeywordsRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    seed: str = ""
    locale: str = "Ahmedabad, Gujarat"


class SuggestKeywordsResponse(MongoModel):
    keywords: list[dict[str, object]]


class GbpPostWriteRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    topic: str = ""
    offer: str = ""
    tone: str = "friendly"


class GbpPostWriteResponse(MongoModel):
    summary: str
    call_to_action: str = Field(default="LEARN_MORE", alias="callToAction")
    variants: list[str] = Field(default_factory=list)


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
