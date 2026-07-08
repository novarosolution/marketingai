"""Versioned AI prompts — auto-improve, A/B, approval."""

from __future__ import annotations

import pytest
from bson import ObjectId

from app.services.ai_prompt_defaults import default_prompt_for_feature
from app.services.ai_prompts import (
    LOW_ACCEPTANCE_THRESHOLD,
    approve_prompt_version,
    ensure_default_prompts,
    evaluate_ab_tests,
    merge_versioned_system,
    propose_improved_prompt,
    promote_ab_winner,
    resolve_prompt_for_feature,
)
from app.services.brain.interactions import apply_feedback, log_interaction
from tests.fake_mongo import FakeDB


@pytest.fixture
def db():
    return FakeDB()


@pytest.fixture
def team_id():
    return ObjectId()


@pytest.fixture
def founder(team_id):
    return {"_id": ObjectId(), "teamId": team_id, "role": "founder", "name": "Founder", "email": "f@test.io"}


@pytest.mark.asyncio
async def test_ensure_default_prompts_seeds_live(db, team_id):
    await ensure_default_prompts(db, team_id)
    live = await db.ai_prompt_versions.find_one({"teamId": team_id, "feature": "email", "status": "live"})
    assert live is not None
    assert live["version"] == 1
    assert "Novaro email" in live["template"] or "email" in live["template"].lower()


@pytest.mark.asyncio
async def test_merge_versioned_system_keeps_client_block():
    role = default_prompt_for_feature("email")
    caller = f"{role}\n\nCLIENT-AWARE OUTPUT RULES (mandatory)\nMatch brand tone."
    merged = merge_versioned_system("IMPROVED ROLE", caller)
    assert merged.startswith("IMPROVED ROLE")
    assert "CLIENT-AWARE OUTPUT RULES" in merged


@pytest.mark.asyncio
async def test_propose_improved_when_low_acceptance(db, team_id, founder):
    await ensure_default_prompts(db, team_id)
    live = await db.ai_prompt_versions.find_one({"teamId": team_id, "feature": "email", "status": "live"})
    live_id = str(live["_id"])
    for i in range(10):
        iid = await log_interaction(
            db,
            team_id=team_id,
            feature="email",
            prompt=f"p{i}",
            response="bad",
            route="premium",
            provider="claude",
            prompt_version_id=live_id,
        )
        await apply_feedback(db, interaction_id=iid, action="rejected")
    result = await propose_improved_prompt(db, team_id, "email", force=True)
    assert not result["skipped"]
    assert result["proposedVersionId"]
    proposed = await db.ai_prompt_versions.find_one({"_id": ObjectId(result["proposedVersionId"])})
    assert proposed["status"] == "pending_review"
    assert proposed["version"] == 2


@pytest.mark.asyncio
async def test_approve_starts_ab_test(db, team_id, founder):
    await ensure_default_prompts(db, team_id)
    live = await db.ai_prompt_versions.find_one({"teamId": team_id, "feature": "email", "status": "live"})
    ins = await db.ai_prompt_versions.insert_one(
        {
            "teamId": team_id,
            "feature": "email",
            "version": 2,
            "label": "v2 test",
            "template": "Improved email prompt",
            "status": "pending_review",
            "parentVersionId": live["_id"],
            "improvementNotes": "test",
            "createdAt": live["createdAt"],
        }
    )
    result = await approve_prompt_version(
        db, team_id, str(ins.inserted_id), founder, start_ab_test=True
    )
    assert result["startedAbTest"]
    assert result["abTestId"]
    test = await db.ai_prompt_ab_tests.find_one({"_id": ObjectId(result["abTestId"])})
    assert test["status"] == "running"


@pytest.mark.asyncio
async def test_ab_resolve_and_promote_winner(db, team_id, founder):
    await ensure_default_prompts(db, team_id)
    live = await db.ai_prompt_versions.find_one({"teamId": team_id, "feature": "email", "status": "live"})
    challenger = await db.ai_prompt_versions.insert_one(
        {
            "teamId": team_id,
            "feature": "email",
            "version": 2,
            "label": "v2",
            "template": "Challenger prompt",
            "status": "ab_challenger",
            "parentVersionId": live["_id"],
            "createdAt": live["createdAt"],
        }
    )
    test_ins = await db.ai_prompt_ab_tests.insert_one(
        {
            "teamId": team_id,
            "feature": "email",
            "status": "running",
            "controlVersionId": live["_id"],
            "challengerVersionId": challenger.inserted_id,
            "startedAt": live["createdAt"],
            "minSamplesPerVariant": 3,
        }
    )
    test_id = str(test_ins.inserted_id)
    control_id = str(live["_id"])
    challenger_id = str(challenger.inserted_id)

    for i in range(4):
        iid = await log_interaction(
            db,
            team_id=team_id,
            feature="email",
            prompt="c",
            response="r",
            route="premium",
            provider="claude",
            prompt_version_id=control_id,
            prompt_ab_test_id=test_id,
            prompt_ab_variant="control",
        )
        await apply_feedback(db, interaction_id=iid, action="rejected")
    for i in range(4):
        iid = await log_interaction(
            db,
            team_id=team_id,
            feature="email",
            prompt="c",
            response="r",
            route="premium",
            provider="claude",
            prompt_version_id=challenger_id,
            prompt_ab_test_id=test_id,
            prompt_ab_variant="challenger",
        )
        await apply_feedback(db, interaction_id=iid, action="accepted")

    updated = await evaluate_ab_tests(db, team_id)
    assert updated and updated[0]["winner"] == "challenger"

    resolution = await resolve_prompt_for_feature(db, team_id, "email", user_id=founder["_id"])
    assert resolution.version_id in (control_id, challenger_id)

    await promote_ab_winner(db, team_id, test_id, founder, "challenger")
    new_live = await db.ai_prompt_versions.find_one({"_id": challenger.inserted_id})
    assert new_live["status"] == "live"


def test_low_acceptance_threshold_sane():
    assert 0 < LOW_ACCEPTANCE_THRESHOLD < 1
