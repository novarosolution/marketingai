"""Demo wipe script helpers."""

from __future__ import annotations

import pytest

from app.services.demo_clients import DEMO_CLIENT_NAMES


def test_demo_client_names_fixed():
    assert len(DEMO_CLIENT_NAMES) == 4
    assert "Sahaj Clinic" in DEMO_CLIENT_NAMES
    assert "UrbanThread" in DEMO_CLIENT_NAMES
