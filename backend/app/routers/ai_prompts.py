"""AI prompt versioning — settings API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.ai_prompts import (
    AIPromptDashboard,
    ApprovePromptVersionRequest,
    AutoImproveResult,
    PromoteABWinnerRequest,
)
from app.services.ai_prompts import (
    approve_prompt_version,
    evaluate_ab_tests,
    list_prompt_dashboard,
    propose_improved_prompt,
    promote_ab_winner,
    reject_prompt_version,
    run_auto_improve_job,
)
from app.services.audit import log_audit

router = APIRouter(prefix="/settings/ai/prompts", tags=["ai-prompts"])


@router.get("", response_model=AIPromptDashboard)
async def get_prompt_dashboard(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    return await list_prompt_dashboard(db, user["teamId"])


@router.post("/auto-improve", response_model=list[AutoImproveResult])
async def trigger_auto_improve_job(
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[dict[str, Any]]:
    results = await run_auto_improve_job(db)
    await log_audit(
        db,
        user=user,
        action="execute",
        resource="ai_prompt_auto_improve",
        resource_id=str(user["teamId"]),
        meta={"proposed": len(results)},
    )
    return results


@router.post("/features/{feature}/propose", response_model=AutoImproveResult)
async def propose_feature_improvement(
    feature: str,
    force: bool = Query(False),
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    result = await propose_improved_prompt(db, user["teamId"], feature, force=force)
    if not result.get("skipped"):
        await log_audit(
            db,
            user=user,
            action="create",
            resource="ai_prompt_version",
            resource_id=result.get("proposedVersionId", feature),
            meta={"feature": feature, "auto": True},
        )
    return result


@router.post("/versions/{version_id}/approve")
async def approve_version(
    version_id: str,
    payload: ApprovePromptVersionRequest,
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    result = await approve_prompt_version(
        db,
        user["teamId"],
        version_id,
        user,
        start_ab_test=payload.start_ab_test,
        notes=payload.notes,
    )
    await log_audit(
        db,
        user=user,
        action="approve",
        resource="ai_prompt_version",
        resource_id=version_id,
        meta=result,
    )
    return result


@router.post("/versions/{version_id}/reject", status_code=204)
async def reject_version(
    version_id: str,
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    await reject_prompt_version(db, user["teamId"], version_id)
    await log_audit(
        db,
        user=user,
        action="reject",
        resource="ai_prompt_version",
        resource_id=version_id,
    )


@router.post("/ab-tests/evaluate")
async def evaluate_tests(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    updated = await evaluate_ab_tests(db, user["teamId"])
    return {"updated": updated}


@router.post("/ab-tests/{test_id}/promote")
async def promote_test_winner(
    test_id: str,
    payload: PromoteABWinnerRequest,
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    result = await promote_ab_winner(
        db, user["teamId"], test_id, user, payload.winner
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="ai_prompt_ab_test",
        resource_id=test_id,
        meta=result,
    )
    return result
