"""Startup validation and integration status logging."""

from __future__ import annotations

import logging

from app.config import Settings, settings

logger = logging.getLogger(__name__)

_DEV_JWT_SECRETS = frozenset({"change-me", "change-me-refresh", "dev-jwt-secret-change-in-production", "dev-jwt-refresh-secret-change-in-production"})


def validate_startup_config(cfg: Settings | None = None) -> None:
    """Warn on weak dev secrets; never crash on missing provider keys."""
    cfg = cfg or settings
    if cfg.is_production():
        if cfg.jwt_secret in _DEV_JWT_SECRETS or cfg.jwt_refresh_secret in _DEV_JWT_SECRETS:
            raise RuntimeError("JWT_SECRET and JWT_REFRESH_SECRET must be set to strong values in ENV=prod")
        if not cfg.encryption_key or len(cfg.encryption_key) < 32:
            raise RuntimeError("ENCRYPTION_KEY must be at least 32 characters in ENV=prod")
        if not cfg.cookie_secure:
            logger.warning("COOKIE_SECURE=false in production — set COOKIE_SECURE=true for HTTPS")


def log_integration_status(cfg: Settings | None = None) -> None:
    """Log LIVE vs MOCK for each integration at boot."""
    cfg = cfg or settings
    validate_startup_config(cfg)
    logger.info("Novaro config ENV=%s API_BASE_URL=%s", cfg.env, cfg.api_base_url)
    logger.info("Integration status:")
    for name, status in sorted(cfg.integration_status().items()):
        logger.info("  %-12s %s", name, status)
    live = [k for k, v in cfg.integration_status().items() if v == "LIVE"]
    mock = [k for k, v in cfg.integration_status().items() if v == "MOCK"]
    logger.info("Summary: %d LIVE (%s), %d MOCK", len(live), ", ".join(live) or "none", len(mock))
