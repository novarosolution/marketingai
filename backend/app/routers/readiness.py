"""Founder-only setup & readiness checklist."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.readiness import ReadinessChecklist
from app.services.readiness import build_readiness_checklist

router = APIRouter(prefix="/readiness", tags=["readiness"])


@router.get("/checklist", response_model=ReadinessChecklist)
async def get_readiness_checklist(
    run_tests: bool = Query(default=False, alias="runTests"),
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ReadinessChecklist:
    """Live platform readiness — config, integrations, webhooks, clients, production."""
    return await build_readiness_checklist(
        db,
        team_id=user["teamId"],
        run_tests=run_tests,
    )
