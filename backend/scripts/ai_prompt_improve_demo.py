"""AI prompt auto-improve + A/B demo — email feature end-to-end."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bson import ObjectId

from app.db import close_db, connect_db, get_client
from app.models.common import utc_now
from app.services.ai_prompts import (
    approve_prompt_version,
    evaluate_ab_tests,
    list_prompt_dashboard,
    propose_improved_prompt,
    promote_ab_winner,
)
from app.services.brain.interactions import apply_feedback, log_interaction


async def _seed_feedback(db, team_id, feature: str, version_id: str, *, accepted: int, rejected: int, edited: int):
    for i in range(accepted):
        iid = await log_interaction(
            db,
            team_id=team_id,
            feature=feature,
            prompt=f"Write email #{i}",
            response=f"Generic email draft {i}",
            route="premium",
            provider="claude",
            prompt_version_id=version_id,
        )
        await apply_feedback(db, interaction_id=iid, action="accepted")
    for i in range(rejected):
        iid = await log_interaction(
            db,
            team_id=team_id,
            feature=feature,
            prompt=f"Write email bad #{i}",
            response=f"Vague filler email {i}",
            route="premium",
            provider="claude",
            prompt_version_id=version_id,
        )
        await apply_feedback(db, interaction_id=iid, action="rejected", reject_reason="Too generic")
    for i in range(edited):
        iid = await log_interaction(
            db,
            team_id=team_id,
            feature=feature,
            prompt=f"Write email edit #{i}",
            response=f"Draft without CTA {i}",
            route="premium",
            provider="claude",
            prompt_version_id=version_id,
        )
        await apply_feedback(
            db,
            interaction_id=iid,
            action="edited",
            edited_response=f"Hi — here's your offer with a clear CTA. Reply YES to book. ({i})",
        )


async def _seed_ab_outcomes(db, team_id, feature: str, control_id: str, challenger_id: str, test_id: str):
    # Control: mediocre acceptance
    for i in range(8):
        iid = await log_interaction(
            db,
            team_id=team_id,
            feature=feature,
            prompt=f"AB control {i}",
            response="Generic",
            route="premium",
            provider="claude",
            prompt_version_id=control_id,
            prompt_ab_test_id=test_id,
            prompt_ab_variant="control",
        )
        await apply_feedback(db, interaction_id=iid, action="accepted" if i % 2 == 0 else "rejected")
    # Challenger: better acceptance
    for i in range(8):
        iid = await log_interaction(
            db,
            team_id=team_id,
            feature=feature,
            prompt=f"AB challenger {i}",
            response="Specific with CTA",
            route="premium",
            provider="claude",
            prompt_version_id=challenger_id,
            prompt_ab_test_id=test_id,
            prompt_ab_variant="challenger",
        )
        await apply_feedback(db, interaction_id=iid, action="accepted" if i < 6 else "edited", edited_response="Better" if i >= 6 else None)


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()

    team = await db.teams.find_one({})
    user = await db.users.find_one({"teamId": team["_id"], "role": "founder"}) if team else None
    if not team or not user:
        print("Need team + founder user in DB.")
        await close_db()
        return

    feature = "email"
    team_id = team["_id"]
    user_doc = {"_id": user["_id"], "teamId": team_id, "name": user.get("name"), "email": user.get("email")}

    print(f"Team: {team_id} | Feature: {feature}\n")

    # Step 1: ensure live v1 + low acceptance feedback
    from app.services.ai_prompts import ensure_default_prompts

    await ensure_default_prompts(db, team_id)
    live = await db.ai_prompt_versions.find_one({"teamId": team_id, "feature": feature, "status": "live"})
    live_id = str(live["_id"])
    print(f"Live prompt: {live.get('label')} ({live_id[:8]}…)")
    print(f"Template preview: {live.get('template','')[:120]}…\n")

    await _seed_feedback(db, team_id, feature, live_id, accepted=2, rejected=6, edited=2)
    print("Seeded 10 feedback signals (low acceptance)\n")

    # Step 2: auto-improve
    print("--- Auto-improve proposal ---")
    proposal = await propose_improved_prompt(db, team_id, feature, force=True)
    print(f"Result: skipped={proposal.get('skipped')} id={proposal.get('proposedVersionId')}")
    proposed_id = proposal.get("proposedVersionId")
    if not proposed_id:
        await close_db()
        return

    proposed = await db.ai_prompt_versions.find_one({"_id": ObjectId(proposed_id)})
    print(f"Proposed v{proposed.get('version')} preview:\n{proposed.get('template','')[:400]}…\n")

    # Step 3: human approve → start A/B
    print("--- Founder approves → A/B test ---")
    approval = await approve_prompt_version(
        db, team_id, proposed_id, user_doc, start_ab_test=True, notes="Demo approval"
    )
    test_id = approval["abTestId"]
    print(f"A/B test started: {test_id}\n")

    # Step 4: simulate A/B traffic
    test = await db.ai_prompt_ab_tests.find_one({"_id": ObjectId(test_id)})
    await _seed_ab_outcomes(
        db,
        team_id,
        feature,
        str(test["controlVersionId"]),
        str(test["challengerVersionId"]),
        test_id,
    )
    print("Simulated 16 A/B interactions (control 50%, challenger ~75% acceptance)\n")

    # Step 5: evaluate + promote
    print("--- Evaluate A/B ---")
    eval_result = await evaluate_ab_tests(db, team_id)
    print(f"Ready to promote: {eval_result}\n")

    test = await db.ai_prompt_ab_tests.find_one({"_id": ObjectId(test_id)})
    winner = test.get("winner") or "challenger"
    print(f"--- Promote winner: {winner} ---")
    promo = await promote_ab_winner(db, team_id, test_id, user_doc, winner)
    print(f"Promoted: liveVersionId={promo.get('liveVersionId')}\n")

    # Dashboard snapshot
    dash = await list_prompt_dashboard(db, team_id)
    row = next((f for f in dash["features"] if f["feature"] == feature), None)
    if row:
        lv = row.get("liveVersion") or {}
        stats = lv.get("stats") or {}
        print("--- AI Settings dashboard snapshot ---")
        print(f"Live: v{lv.get('version')} · acceptance {stats.get('acceptanceRate', 0):.0%} · edit {stats.get('editRate', 0):.0%}")
        print(f"Versions on file: {len(row.get('versions', []))}")
        ab = row.get("activeAbTest")
        print(f"Active A/B: {'none' if not ab else ab.get('status')}")

    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
