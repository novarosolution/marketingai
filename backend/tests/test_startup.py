"""Tests for startup validation and integration logging."""

from __future__ import annotations

import logging

import pytest

from app.config import Settings
from app.startup import log_integration_status, validate_startup_config


def test_validate_prod_rejects_dev_jwt():
    cfg = Settings(env="prod", jwt_secret="change-me", jwt_refresh_secret="ok-secret-long-enough")
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        validate_startup_config(cfg)


def test_validate_dev_allows_weak_jwt():
    cfg = Settings(env="dev", jwt_secret="change-me")
    validate_startup_config(cfg)  # no raise


def test_log_integration_status(caplog):
    cfg = Settings(
        mongodb_uri="mongodb://localhost:27017/test",
        anthropic_api_key="sk-ant-test",
        env="dev",
    )
    with caplog.at_level(logging.INFO):
        log_integration_status(cfg)
    assert "Integration status" in caplog.text
    assert "anthropic" in caplog.text
    assert "LIVE" in caplog.text
