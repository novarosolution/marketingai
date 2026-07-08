"""Novaro AI persona — consistent voice across features."""

from __future__ import annotations

import pytest

from app.models.ai import ContextUsedSummary
from app.services.ai_client_context import (
    ROLE_EMAIL,
    ROLE_SOCIAL,
    ROLE_STRATEGIST,
    ClientAIPackage,
    build_client_system,
)
from app.services.ai_persona import (
    CLIENT_CONTENT_VOICE_SPLIT,
    PERSONA_MARKER,
    TONE_PRESETS,
    audience_for_feature,
    build_assistant_system,
    build_chat_system,
    build_feature_system,
    build_novaro_persona_block,
    build_system_prompt,
)
from app.services.ai_prompt_defaults import default_prompt_for_feature
from app.services.ai_service import ASSISTANT_SYS, SYS


@pytest.fixture
def sahaaj_pkg():
    ctx = ContextUsedSummary(
        clientId="abc",
        brandName="Sahaj Clinic",
        tone="Warm, trustworthy, never alarmist",
        doSay=["holistic care", "trusted doctors"],
        dontSay=["cheap", "discount bin"],
        offerings=["Diabetes screening", "Seasonal Detox Program"],
    )
    kb = (
        "Brand: Sahaj Clinic — holistic healthcare in Ahmedabad.\n"
        "Voice: Warm, trustworthy. Do say: holistic care. Don't say: cheap."
    )
    return ClientAIPackage(client_id="abc", knowledge_base=kb, context_used=ctx)


def test_persona_marker_in_chat_and_assistant_defaults():
    assert PERSONA_MARKER in SYS
    assert PERSONA_MARKER in ASSISTANT_SYS
    assert "never robotic" in SYS.lower() or "Never robotic" in SYS


def test_persona_consistent_across_team_features():
    chat = build_chat_system("balanced")
    briefing = default_prompt_for_feature("briefing")
    analyze = default_prompt_for_feature("analyze")
    for prompt in (chat, briefing, analyze):
        assert PERSONA_MARKER in prompt
        assert "action-oriented" in prompt.lower() or "Concise and action-oriented" in prompt


def test_client_content_features_use_client_voice_mode():
    assert audience_for_feature("email") == "client_content"
    assert audience_for_feature("social") == "client_content"
    assert audience_for_feature("chat") == "team"

    email_sys = default_prompt_for_feature("email")
    social_sys = default_prompt_for_feature("social")
    assert CLIENT_CONTENT_VOICE_SPLIT.strip() in email_sys
    assert CLIENT_CONTENT_VOICE_SPLIT.strip() in social_sys
    assert "Match the client's brand tone" in email_sys


def test_client_pkg_injects_brand_voice_for_content(sahaaj_pkg):
    system = build_client_system(ROLE_EMAIL, sahaaj_pkg, tone="balanced", feature="email")
    assert PERSONA_MARKER in system
    assert "Sahaj Clinic" in system
    assert "Warm, trustworthy" in system or "holistic care" in system
    assert "CLIENT CONTENT MODE" in system


def test_chat_with_client_uses_dual_voice_not_client_content_mode(sahaaj_pkg):
    system = build_chat_system("balanced", sahaaj_pkg)
    assert PERSONA_MARKER in system
    assert "dual voice" in system.lower() or "CLIENT ATTACHED" in system
    assert "CLIENT CONTENT MODE" not in system


def test_tone_preset_changes_instructions():
    sharp = build_novaro_persona_block("sharp")
    warm = build_novaro_persona_block("warm")
    assert TONE_PRESETS["sharp"] in sharp
    assert TONE_PRESETS["warm"] in warm
    assert sharp != warm


def test_studio_feature_uses_client_content_audience(sahaaj_pkg):
    system = build_feature_system("studio", ROLE_SOCIAL, tone="balanced", pkg=sahaaj_pkg)
    assert "CLIENT CONTENT MODE" in system
    assert sahaaj_pkg.knowledge_base[:20] in system


def test_strategist_role_team_mode(sahaaj_pkg):
    system = build_system_prompt(feature="analyze", feature_hint=ROLE_STRATEGIST, tone="balanced", pkg=sahaaj_pkg)
    assert PERSONA_MARKER in system
    assert "CLIENT CONTENT MODE" not in system
