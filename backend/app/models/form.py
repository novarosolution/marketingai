from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr

FormFieldType = Literal[
    "text", "email", "phone", "textarea", "select", "checkbox", "consent"
]

AutomationAction = Literal["add_tag", "set_lifecycle_stage", "log_note"]


class FormField(MongoModel):
    id: str
    type: FormFieldType
    label: str
    name: str
    required: bool = False
    placeholder: str = ""
    options: list[str] = Field(default_factory=list)


class AutomationRule(MongoModel):
    action: AutomationAction
    value: str = ""


class FormSettings(MongoModel):
    submit_message: str = Field(default="Thank you! We'll be in touch soon.", alias="submitMessage")
    redirect_url: str | None = Field(default=None, alias="redirectUrl")
    tags: list[str] = Field(default_factory=lambda: ["form-lead"])
    automation_rules: list[AutomationRule] = Field(
        default_factory=lambda: [
            AutomationRule(action="add_tag", value="form-lead"),
            AutomationRule(action="set_lifecycle_stage", value="lead"),
        ],
        alias="automationRules",
    )
    exit_intent_enabled: bool = Field(default=False, alias="exitIntentEnabled")
    exit_intent_title: str = Field(
        default="Wait — get a free strategy call!", alias="exitIntentTitle"
    )
    exit_intent_body: str = Field(
        default="Share your details and we'll reach out on WhatsApp within 24 hours.",
        alias="exitIntentBody",
    )
    consent_text: str = Field(
        default=(
            "I consent to Novaro processing my personal data to respond to my inquiry, "
            "in accordance with India's DPDP Act 2023. I may withdraw consent anytime."
        ),
        alias="consentText",
    )
    dpdp_consent_required: bool = Field(default=True, alias="dpdpConsentRequired")
    honeypot_field: str = Field(default="_hp", alias="honeypotField")


class FormBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    fields: list[FormField] = Field(default_factory=list)
    settings: FormSettings = Field(default_factory=FormSettings)
    embed_code: str = Field(default="", alias="embedCode")


class FormCreate(FormBase):
    pass


class FormUpdate(MongoModel):
    name: str | None = None
    fields: list[FormField] | None = None
    settings: FormSettings | None = None


class FormRead(FormBase):
    id: str = Field(alias="_id")


class FormStatsRead(MongoModel):
    form_id: str = Field(alias="formId")
    submission_count: int = Field(alias="submissionCount")
    leads_this_month: int = Field(default=0, alias="leadsThisMonth")


class FormSubmitPayload(MongoModel):
    data: dict[str, Any] = Field(default_factory=dict)
    consent_given: bool = Field(default=False, alias="consentGiven")
    source: str = "form"
    session_id: str | None = Field(default=None, alias="sessionId")
    utm_source: str | None = Field(default=None, alias="utmSource")
    utm_medium: str | None = Field(default=None, alias="utmMedium")
    utm_campaign: str | None = Field(default=None, alias="utmCampaign")
    utm_content: str | None = Field(default=None, alias="utmContent")
    utm_term: str | None = Field(default=None, alias="utmTerm")


class FormSubmitResponse(MongoModel):
    success: bool = True
    contact_id: str | None = Field(default=None, alias="contactId")
    message: str = "Thank you!"
