"""Startup validation and integration status logging."""

from __future__ import annotations

import logging
from urllib.parse import urlparse

from app.config import Settings, settings

logger = logging.getLogger(__name__)

_DEV_JWT_SECRETS = frozenset({"change-me", "change-me-refresh", "dev-jwt-secret-change-in-production", "dev-jwt-refresh-secret-change-in-production"})


def _require_https(url: str, name: str) -> None:
    parsed = urlparse(url.strip())
    if parsed.scheme != "https":
        raise RuntimeError(f"{name} must use https:// in ENV=prod (got {url!r})")


def validate_startup_config(cfg: Settings | None = None) -> None:
    """Warn on weak dev secrets; enforce production hardening."""
    cfg = cfg or settings
    if cfg.is_production():
        if cfg.jwt_secret in _DEV_JWT_SECRETS or cfg.jwt_refresh_secret in _DEV_JWT_SECRETS:
            raise RuntimeError("JWT_SECRET and JWT_REFRESH_SECRET must be set to strong values in ENV=prod")
        if not cfg.encryption_key or len(cfg.encryption_key) < 32:
            raise RuntimeError("ENCRYPTION_KEY must be at least 32 characters in ENV=prod")
        if not cfg.cookie_secure:
            raise RuntimeError("COOKIE_SECURE must be true in ENV=prod")
        if not cfg.rate_limit_enabled:
            raise RuntimeError("RATE_LIMIT_ENABLED must be true in ENV=prod")
        _require_https(cfg.frontend_origin, "FRONTEND_ORIGIN")
        _require_https(cfg.api_base_url, "API_BASE_URL")
        if "localhost" in cfg.mongodb_uri or "127.0.0.1" in cfg.mongodb_uri:
            raise RuntimeError("MONGODB_URI must point to MongoDB Atlas in ENV=prod")
        for origin in cfg.allowed_origins:
            _require_https(origin, "CORS origin")
        if not cfg.sentry_dsn:
            logger.warning("SENTRY_DSN is not set — production errors will not be tracked in Sentry")


def log_integration_status(cfg: Settings | None = None) -> None:
    """Log LIVE vs MOCK for each integration at boot."""
    cfg = cfg or settings
    validate_startup_config(cfg)
    from app.observability.sentry import init_sentry

    init_sentry()
    logger.info("Novaro config ENV=%s API_BASE_URL=%s", cfg.env, cfg.api_base_url)
    logger.info(
        "Security: COOKIE_SECURE=%s rate_limit=%s CORS=%s scheduler=%s",
        cfg.cookie_secure,
        cfg.rate_limit_enabled,
        cfg.allowed_origins,
        cfg.scheduler_enabled,
    )
    logger.info("Integration status:")
    for name, status in sorted(cfg.integration_status().items()):
        logger.info("  %-16s %s", name, status)
    from app.services.ai_providers.registry import provider_status_table

    logger.info("AI provider status:")
    for row in provider_status_table():
        logger.info("  %-16s %-6s %s", row["provider"], row["type"], row["status"])
    live = [k for k, v in cfg.integration_status().items() if v == "LIVE"]
    mock = [k for k, v in cfg.integration_status().items() if v == "MOCK"]
    logger.info("Summary: %d LIVE (%s), %d MOCK", len(live), ", ".join(live) or "none", len(mock))
