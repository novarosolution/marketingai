"""Brand kit per client."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.brand_kit import BrandKitRead, BrandKitUpdate
from app.models.common import utc_now
from app.services.audit import log_audit
from app.services.client_access import assert_client_in_team
from app.utils.crud import model_to_doc, parse_object_id, serialize_doc

router = APIRouter(prefix="/brand-kits", tags=["brand-kits"])

DEFAULT_KIT = {
    "logos": [{"url": "", "label": "Primary", "variant": "primary"}],
    "colors": [
        {"name": "Royal Blue", "hex": "#2A6BFF"},
        {"name": "Cyan Accent", "hex": "#00D4FF"},
        {"name": "Navy Deep", "hex": "#0A1628"},
    ],
    "fonts": [
        {"name": "Heading", "family": "Space Grotesk", "role": "heading"},
        {"name": "Body", "family": "Inter", "role": "body"},
    ],
    "voice": "Professional yet approachable. Gujarat SMB focus. Use ₹ for pricing. Avoid jargon.",
}


@router.get("", response_model=BrandKitRead)
async def get_brand_kit(
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BrandKitRead:
    await assert_client_in_team(db, user, client_id)
    doc = await db.brand_kits.find_one({"clientId": parse_object_id(client_id, "clientId")})
    if not doc:
        client_oid = parse_object_id(client_id, "clientId")
        default = {"clientId": client_oid, **DEFAULT_KIT, "updatedAt": utc_now()}
        result = await db.brand_kits.insert_one(default)
        default["_id"] = result.inserted_id
        return BrandKitRead.model_validate(serialize_doc(default))
    return BrandKitRead.model_validate(serialize_doc(doc))


@router.put("", response_model=BrandKitRead)
async def upsert_brand_kit(
    payload: BrandKitUpdate,
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BrandKitRead:
    await assert_client_in_team(db, user, client_id)
    client_oid = parse_object_id(client_id, "clientId")
    updates = model_to_doc(payload, exclude_unset=True)
    updates["updatedAt"] = utc_now()
    await db.brand_kits.update_one(
        {"clientId": client_oid},
        {"$set": updates, "$setOnInsert": {"clientId": client_oid}},
        upsert=True,
    )
    await log_audit(
        db, user=user, action="update", resource="brand_kits", client_id=client_id
    )
    doc = await db.brand_kits.find_one({"clientId": client_oid})
    return BrandKitRead.model_validate(serialize_doc(doc))
