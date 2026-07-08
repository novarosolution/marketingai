"""Ensure agency users only access clients in their team."""

from __future__ import annotations

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import get_doc_or_404, parse_object_id


async def sub_account_ids_for_team(db: AsyncIOMotorDatabase, team_id: ObjectId) -> list[ObjectId]:
    return await db.sub_accounts.distinct("_id", {"teamId": team_id})


async def assert_client_in_team(
    db: AsyncIOMotorDatabase,
    user: dict,
    client_id: str,
) -> dict:
    """Load client doc or 404 if not in the user's team."""
    client = await get_doc_or_404(db.clients, client_id)
    allowed = {str(x) for x in await sub_account_ids_for_team(db, user["teamId"])}
    if str(client.get("subAccountId")) not in allowed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    return client


async def client_ids_for_user(db: AsyncIOMotorDatabase, user: dict) -> list[ObjectId]:
    sub_ids = await sub_account_ids_for_team(db, user["teamId"])
    if not sub_ids:
        return []
    return await db.clients.distinct("_id", {"subAccountId": {"$in": sub_ids}})


def parse_client_id(client_id: str) -> ObjectId:
    return parse_object_id(client_id, "clientId")
