"""Lead scoring configuration API."""

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.lead_scoring import LeadScoringConfigRead, LeadScoringConfigUpdate
from app.services.audit import log_audit
from app.services.lead_scoring import DEFAULT_RULES, get_rules
from app.utils.crud import parse_object_id

router = APIRouter(prefix="/lead-scoring", tags=["lead-scoring"])


@router.get("/config", response_model=LeadScoringConfigRead)
async def get_scoring_config(
    client_id: str | None = Query(None, alias="clientId"),
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> LeadScoringConfigRead:
    rules = await get_rules(db, client_id)
    doc = await db.lead_scoring_config.find_one(
        {"clientId": parse_object_id(client_id, "clientId") if client_id else None}
    )
    if doc:
        return LeadScoringConfigRead.model_validate(doc)
    return LeadScoringConfigRead(
        clientId=client_id,
        rules=rules,
    )


@router.put("/config", response_model=LeadScoringConfigRead)
async def update_scoring_config(
    payload: LeadScoringConfigUpdate,
    client_id: str | None = Query(None, alias="clientId"),
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> LeadScoringConfigRead:
    client_oid = parse_object_id(client_id, "clientId") if client_id else None
    rules_doc = [r.model_dump(by_alias=True) for r in payload.rules]
    await db.lead_scoring_config.update_one(
        {"clientId": client_oid},
        {"$set": {"clientId": client_oid, "rules": rules_doc}},
        upsert=True,
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="lead_scoring_config",
        resource_id=client_id or "global",
        client_id=client_id,
    )
    doc = await db.lead_scoring_config.find_one({"clientId": client_oid})
    return LeadScoringConfigRead.model_validate(doc)
