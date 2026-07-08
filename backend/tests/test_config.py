"""Config env var aliases and provider helpers."""

from app.config import Settings


def test_email_provider_key_alias(monkeypatch):
    monkeypatch.setenv("EMAIL_PROVIDER_KEY", "re_test_key")
    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    s = Settings()
    assert s.email_provider_key == "re_test_key"
    assert s.email_configured() is True


def test_legacy_resend_key_alias(monkeypatch):
    monkeypatch.setenv("RESEND_API_KEY", "re_legacy")
    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    s = Settings()
    assert s.email_provider_key == "re_legacy"


def test_whatsapp_token_aliases(monkeypatch):
    monkeypatch.setenv("WHATSAPP_TOKEN", "tok123")
    monkeypatch.setenv("WHATSAPP_PHONE_ID", "phone456")
    s = Settings()
    assert s.whatsapp_token == "tok123"
    assert s.whatsapp_phone_id == "phone456"
    assert s.whatsapp_configured() is True
    assert s.whatsapp_access_token == "tok123"


def test_sms_composite_key(monkeypatch):
    monkeypatch.setenv("SMS_PROVIDER_KEY", "ACabc:secret_token")
    monkeypatch.setenv("SMS_FROM_NUMBER", "+919876543210")
    s = Settings()
    assert s.sms_account_id == "ACabc"
    assert s.sms_provider_key == "secret_token"
    assert s.sms_configured() is True


def test_storage_s3_aliases(monkeypatch):
    monkeypatch.setenv("STORAGE_PROVIDER", "s3")
    monkeypatch.setenv("STORAGE_KEY", "AKIA...")
    monkeypatch.setenv("STORAGE_SECRET", "secret")
    monkeypatch.setenv("STORAGE_BUCKET", "my-bucket")
    s = Settings()
    assert s.aws_s3_bucket == "my-bucket"
    assert s.storage_configured() is True


def test_integration_status_mock_by_default():
    s = Settings(
        mongodb_uri="mongodb://localhost:27017/test",
        jwt_secret="x",
        jwt_refresh_secret="y",
        anthropic_api_key="",
    )
    status = s.integration_status()
    assert status["anthropic"] == "MOCK"
    assert status["email"] == "MOCK"
    assert status["mongodb"] == "LIVE"


def test_integration_status_anthropic_live(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    s = Settings()
    assert s.integration_status()["anthropic"] == "LIVE"


def test_env_validation_rejects_invalid(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    try:
        Settings()
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "ENV must be one of" in str(exc)


def test_meta_oauth_redirect_default(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", "http://localhost:8000")
    s = Settings()
    assert s.meta_oauth_redirect_uri() == "http://localhost:8000/api/social/accounts/meta/callback"


def test_msg91_sms_configured(monkeypatch):
    monkeypatch.setenv("SMS_PROVIDER", "msg91")
    monkeypatch.setenv("MSG91_AUTH_KEY", "key123")
    monkeypatch.setenv("SMS_FROM_NUMBER", "NOVARO")
    s = Settings()
    assert s.sms_configured() is True
