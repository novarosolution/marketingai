from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core
    env: str = "dev"
    mongodb_uri: str = "mongodb://localhost:27017/novaro"
    jwt_secret: str = "change-me"
    jwt_refresh_secret: str = "change-me-refresh"
    encryption_key: str = ""
    frontend_origin: str = "http://localhost:3000"
    api_base_url: str = "http://localhost:8000"
    cookie_secure: bool = False
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 10
    cors_origins: str = ""
    # Run APScheduler jobs in this process (set false on extra backend replicas)
    scheduler_enabled: bool = True
    scheduler_timezone: str = "Asia/Kolkata"
    app_version: str = Field(
        default="",
        validation_alias=AliasChoices("APP_VERSION", "RENDER_GIT_COMMIT", "RAILWAY_GIT_COMMIT_SHA"),
    )

    # Observability
    sentry_dsn: str = ""
    sentry_traces_sample_rate: float = 0.1

    # AI — Anthropic Claude (premium finalizer)
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"

    # AI — free text providers (optional; cascade uses when configured)
    gemini_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("GEMINI_API_KEY", "GOOGLE_AI_API_KEY"),
    )
    gemini_model: str = "gemini-flash-latest"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_whisper_model: str = "whisper-large-v3"
    openrouter_api_key: str = ""
    openrouter_model: str = "meta-llama/llama-3.3-70b-instruct:free"
    openai_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("OPENAI_API_KEY"),
    )
    openai_model: str = "gpt-4o-mini"

    # AI — image providers (Pollinations is keyless)
    huggingface_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("HUGGINGFACE_API_KEY", "HF_TOKEN"),
    )
    huggingface_image_model: str = "black-forest-labs/FLUX.1-dev"
    huggingface_text_model: str = "moonshotai/Kimi-K2-Instruct-0905"
    huggingface_inference_provider: str = Field(
        default="wavespeed",
        validation_alias=AliasChoices(
            "HUGGINGFACE_INFERENCE_PROVIDER",
            "HF_INFERENCE_PROVIDER",
        ),
    )
    cloudflare_api_token: str = ""
    cloudflare_account_id: str = ""
    cloudflare_image_model: str = "@cf/black-forest-labs/flux-1-schnell"
    cloudflare_video_model: str = "pruna/p-video"
    cloudflare_ai_gateway_id: str = Field(
        default="default",
        validation_alias=AliasChoices("CLOUDFLARE_AI_GATEWAY_ID", "CF_AI_GATEWAY_ID"),
    )

    # Fal.ai — optional image + video (https://fal.ai/dashboard/keys → fal_sk_...)
    fal_api_key: str = Field(default="", validation_alias=AliasChoices("FAL_API_KEY", "FAL_KEY"))
    fal_image_model: str = "fal-ai/flux/schnell"
    fal_video_model: str = "fal-ai/minimax/video-01-live"

    # AWS Bedrock — primary free-tier AI (uses AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY)
    bedrock_enabled: bool = True
    bedrock_region: str = Field(
        default="us-east-1",
        validation_alias=AliasChoices("BEDROCK_REGION", "AWS_BEDROCK_REGION"),
    )
    bedrock_model_id: str = "amazon.nova-lite-v1:0"
    bedrock_image_model_id: str = "amazon.titan-image-generator-v2:0"
    bedrock_prefer_over_claude: bool = False

    brain_confidence_threshold: float = 0.78
    brain_enabled: bool = True

    # Novaro-only personal chat — optional self-hosted local phrasing (default OFF)
    novaro_local_compose_enabled: bool = False
    novaro_local_compose_url: str = Field(
        default="",
        description="Self-hosted model endpoint e.g. http://localhost:11434/api/generate (Ollama)",
    )
    novaro_local_compose_model: str = "llama3.2"

    # Google Custom Search (Novaro Brain web research step)
    google_search_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("GOOGLE_SEARCH_API_KEY", "GOOGLE_CSE_API_KEY"),
    )
    google_cse_id: str = Field(
        default="",
        validation_alias=AliasChoices("GOOGLE_CSE_ID", "GOOGLE_SEARCH_ENGINE_ID"),
    )

    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_redirect_uri: str = ""
    meta_webhook_verify_token: str = Field(
        default="",
        validation_alias=AliasChoices(
            "META_WEBHOOK_VERIFY_TOKEN",
            "WHATSAPP_VERIFY_TOKEN",
        ),
    )

    # Google (Ads, GA4, Calendar OAuth)
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = ""
    google_ads_developer_token: str = ""

    # LinkedIn Social (optional)
    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""

    # Email — single provider key (Resend / SendGrid / Brevo / SES / Postmark)
    email_provider: str = "mock"
    email_from: str = "Novaro <noreply@novaro.in>"
    product_name: str = Field(default="", validation_alias=AliasChoices("PRODUCT_NAME", "APP_NAME"))
    support_email: str = Field(default="", validation_alias=AliasChoices("SUPPORT_EMAIL"))
    email_provider_key: str = Field(
        default="",
        validation_alias=AliasChoices(
            "EMAIL_PROVIDER_KEY",
            "EMAIL_API_KEY",
            "RESEND_API_KEY",
            "SENDGRID_API_KEY",
            "BREVO_API_KEY",
        ),
    )

    # Web Push (VAPID) — generate with: python scripts/gen_vapid_keys.py
    vapid_public_key: str = Field(default="", validation_alias=AliasChoices("VAPID_PUBLIC_KEY"))
    vapid_private_key: str = Field(default="", validation_alias=AliasChoices("VAPID_PRIVATE_KEY"))
    vapid_contact_email: str = Field(default="support@novaro.in", validation_alias=AliasChoices("VAPID_CONTACT_EMAIL"))

    # WhatsApp Cloud API
    whatsapp_token: str = Field(
        default="",
        validation_alias=AliasChoices("WHATSAPP_TOKEN", "WHATSAPP_ACCESS_TOKEN"),
    )
    whatsapp_phone_id: str = Field(
        default="",
        validation_alias=AliasChoices(
            "WHATSAPP_PHONE_ID",
            "WHATSAPP_PHONE_NUMBER_ID",
        ),
    )
    whatsapp_waba_id: str = ""
    whatsapp_verify_token: str = "novaro-verify"

    # SMS — Twilio or MSG91 (India)
    sms_provider: str = "mock"
    sms_provider_key: str = Field(
        default="",
        validation_alias=AliasChoices(
            "SMS_PROVIDER_KEY",
            "TWILIO_AUTH_TOKEN",
            "MSG91_AUTH_KEY",
        ),
    )
    sms_from_number: str = Field(
        default="",
        validation_alias=AliasChoices(
            "SMS_FROM_NUMBER",
            "TWILIO_FROM",
            "TWILIO_FROM_NUMBER",
        ),
    )
    sms_account_id: str = Field(
        default="",
        validation_alias=AliasChoices("SMS_ACCOUNT_ID", "TWILIO_ACCOUNT_SID"),
    )
    msg91_webhook_secret: str = Field(
        default="",
        validation_alias=AliasChoices("MSG91_WEBHOOK_SECRET", "MSG91_WEBHOOK_TOKEN"),
    )

    # Payments (client invoices)
    default_payment_provider: str = "razorpay"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    # Object storage — S3 or Cloudinary
    storage_provider: str = "mock"
    storage_key: str = Field(
        default="",
        validation_alias=AliasChoices(
            "STORAGE_KEY",
            "AWS_ACCESS_KEY_ID",
            "CLOUDINARY_API_KEY",
        ),
    )
    storage_secret: str = Field(
        default="",
        validation_alias=AliasChoices(
            "STORAGE_SECRET",
            "AWS_SECRET_ACCESS_KEY",
            "CLOUDINARY_API_SECRET",
        ),
    )
    storage_bucket: str = Field(
        default="",
        validation_alias=AliasChoices(
            "STORAGE_BUCKET",
            "AWS_S3_BUCKET",
            "CLOUDINARY_CLOUD_NAME",
        ),
    )
    storage_public_base_url: str = Field(
        default="",
        validation_alias=AliasChoices(
            "STORAGE_PUBLIC_BASE_URL",
            "AWS_S3_PUBLIC_BASE_URL",
        ),
    )
    storage_region: str = Field(
        default="ap-south-1",
        validation_alias=AliasChoices("STORAGE_REGION", "AWS_REGION"),
    )
    cloudinary_upload_preset: str = ""

    @field_validator("env")
    @classmethod
    def _normalize_env(cls, v: str) -> str:
        normalized = (v or "dev").strip().lower()
        if normalized not in ("dev", "staging", "prod"):
            raise ValueError("ENV must be one of: dev, staging, prod")
        return normalized

    @model_validator(mode="after")
    def _parse_sms_composite_key(self) -> Settings:
        """Allow SMS_PROVIDER_KEY=account_sid:auth_token for Twilio."""
        if self.sms_provider_key and ":" in self.sms_provider_key and not self.sms_account_id:
            sid, token = self.sms_provider_key.split(":", 1)
            object.__setattr__(self, "sms_account_id", sid.strip())
            object.__setattr__(self, "sms_provider_key", token.strip())
        if not self.meta_webhook_verify_token and self.whatsapp_verify_token:
            object.__setattr__(self, "meta_webhook_verify_token", self.whatsapp_verify_token)
        return self

    @property
    def allowed_origins(self) -> list[str]:
        if self.cors_origins.strip():
            return [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return [self.frontend_origin]

    # --- Backward-compatible accessors used by services ---

    @property
    def resend_api_key(self) -> str:
        return self.email_provider_key if self.email_provider == "resend" else ""

    @property
    def sendgrid_api_key(self) -> str:
        return self.email_provider_key if self.email_provider == "sendgrid" else ""

    @property
    def brevo_api_key(self) -> str:
        return self.email_provider_key if self.email_provider == "brevo" else ""

    @property
    def whatsapp_access_token(self) -> str:
        return self.whatsapp_token

    @property
    def whatsapp_phone_number_id(self) -> str:
        return self.whatsapp_phone_id

    @property
    def twilio_account_sid(self) -> str:
        return self.sms_account_id

    @property
    def twilio_auth_token(self) -> str:
        return self.sms_provider_key

    @property
    def twilio_from_number(self) -> str:
        return self.sms_from_number

    @property
    def aws_access_key_id(self) -> str:
        return self.storage_key

    @property
    def aws_secret_access_key(self) -> str:
        return self.storage_secret

    @property
    def aws_s3_bucket(self) -> str:
        return self.storage_bucket if self.storage_provider == "s3" else ""

    @property
    def aws_s3_public_base_url(self) -> str:
        return self.storage_public_base_url

    @property
    def aws_region(self) -> str:
        return self.storage_region

    @property
    def cloudinary_cloud_name(self) -> str:
        return self.storage_bucket if self.storage_provider == "cloudinary" else ""

    @property
    def cloudinary_api_key(self) -> str:
        return self.storage_key if self.storage_provider == "cloudinary" else ""

    @property
    def cloudinary_api_secret(self) -> str:
        return self.storage_secret if self.storage_provider == "cloudinary" else ""

    def email_configured(self) -> bool:
        return self.email_provider != "mock" and bool(self.email_provider_key)

    def anthropic_configured(self) -> bool:
        return bool(self.anthropic_api_key)

    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)

    def groq_configured(self) -> bool:
        return bool(self.groq_api_key)

    def openrouter_configured(self) -> bool:
        return bool(self.openrouter_api_key)

    def openai_configured(self) -> bool:
        return bool(self.openai_api_key)

    def huggingface_configured(self) -> bool:
        return bool(self.huggingface_api_key)

    def cloudflare_ai_configured(self) -> bool:
        return bool(self.cloudflare_api_token and self.cloudflare_account_id)

    def fal_configured(self) -> bool:
        return bool(self.fal_api_key)

    def google_search_configured(self) -> bool:
        return bool(self.google_search_api_key and self.google_cse_id)

    def bedrock_configured(self) -> bool:
        return (
            self.bedrock_enabled
            and bool(self.aws_access_key_id and self.aws_secret_access_key)
            and bool(self.bedrock_model_id)
        )

    def meta_configured(self) -> bool:
        return bool(self.meta_app_id and self.meta_app_secret)

    def google_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    def google_ads_configured(self) -> bool:
        return self.google_configured() and bool(self.google_ads_developer_token)

    def linkedin_configured(self) -> bool:
        return bool(self.linkedin_client_id and self.linkedin_client_secret)

    def whatsapp_configured(self) -> bool:
        return bool(self.whatsapp_token and self.whatsapp_phone_id)

    def sms_configured(self) -> bool:
        if self.sms_provider == "msg91":
            return bool(self.sms_provider_key and self.sms_from_number)
        return bool(self.sms_account_id and self.sms_provider_key and self.sms_from_number)

    def razorpay_configured(self) -> bool:
        return bool(self.razorpay_key_id and self.razorpay_key_secret)

    def stripe_configured(self) -> bool:
        return bool(self.stripe_secret_key)

    def payments_configured(self) -> bool:
        if self.default_payment_provider == "stripe":
            return self.stripe_configured()
        return self.razorpay_configured()

    def storage_configured(self) -> bool:
        if self.storage_provider == "mock":
            return False
        return bool(self.storage_key and self.storage_secret and self.storage_bucket)

    def meta_oauth_redirect_uri(self) -> str:
        if self.meta_redirect_uri:
            return self.meta_redirect_uri
        return f"{self.api_base_url.rstrip('/')}/api/social/accounts/meta/callback"

    def google_oauth_redirect_uri(self) -> str:
        if self.google_redirect_uri:
            return self.google_redirect_uri
        return f"{self.api_base_url.rstrip('/')}/api/integrations/google_ads/callback"

    def integration_status(self) -> dict[str, str]:
        """LIVE = credentials present; MOCK = graceful fallback."""
        return {
            "mongodb": "LIVE" if self.mongodb_uri else "MOCK",
            "anthropic": "LIVE" if self.anthropic_configured() else "MOCK",
            "gemini": "LIVE" if self.gemini_configured() else "MOCK",
            "groq": "LIVE" if self.groq_configured() else "MOCK",
            "openrouter": "LIVE" if self.openrouter_configured() else "MOCK",
            "openai": "LIVE" if self.openai_configured() else "MOCK",
            "bedrock": "LIVE" if self.bedrock_configured() else "MOCK",
            "pollinations": "LIVE",
            "huggingface": "LIVE" if self.huggingface_configured() else "MOCK",
            "cloudflare_ai": "LIVE" if self.cloudflare_ai_configured() else "MOCK",
            "email": "LIVE" if self.email_configured() else "MOCK",
            "whatsapp": "LIVE" if self.whatsapp_configured() else "MOCK",
            "sms": "LIVE" if self.sms_configured() else "MOCK",
            "meta": "LIVE" if self.meta_configured() else "MOCK",
            "google": "LIVE" if self.google_configured() else "MOCK",
            "google_ads": "LIVE" if self.google_ads_configured() else "MOCK",
            "google_business": "LIVE" if self.google_configured() else "MOCK",
            "google_login": "LIVE" if self.google_configured() else "MOCK",
            "linkedin": "LIVE" if self.linkedin_configured() else "MOCK",
            "razorpay": "LIVE" if self.razorpay_configured() else "MOCK",
            "stripe": "LIVE" if self.stripe_configured() else "MOCK",
            "storage": "LIVE" if self.storage_configured() else "MOCK",
        }

    def is_production(self) -> bool:
        return self.env == "prod"


settings = Settings()
