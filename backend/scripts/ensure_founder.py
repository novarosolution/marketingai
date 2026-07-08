"""Ensure the agency founder account exists (idempotent). Run after Mongo starts."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.db import close_db, connect_db, get_client
from app.models.common import utc_now
from app.services.auth import hash_password

FOUNDER_EMAIL = "chaudharykuldip453@gmail.com"
FOUNDER_PASSWORD = "Kuldip@1027"
FOUNDER_NAME = "Kuldip Chaudhary"


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()
    team = await db.teams.find_one({})
    if not team:
        team_id = (await db.teams.insert_one({"name": "Novaro", "createdAt": utc_now()})).inserted_id
    else:
        team_id = team["_id"]

    pw_hash = hash_password(FOUNDER_PASSWORD)
    existing = await db.users.find_one({"email": FOUNDER_EMAIL})
    if existing:
        await db.users.update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "name": FOUNDER_NAME,
                    "passwordHash": pw_hash,
                    "role": "founder",
                    "teamId": team_id,
                }
            },
        )
        print(f"Updated founder: {FOUNDER_EMAIL}")
    else:
        old_founder = await db.users.find_one({"role": "founder"})
        if old_founder:
            await db.users.update_one(
                {"_id": old_founder["_id"]},
                {
                    "$set": {
                        "name": FOUNDER_NAME,
                        "email": FOUNDER_EMAIL,
                        "passwordHash": pw_hash,
                        "role": "founder",
                        "teamId": team_id,
                    }
                },
            )
            print(f"Replaced founder {old_founder.get('email')} -> {FOUNDER_EMAIL}")
        else:
            await db.users.insert_one(
                {
                    "name": FOUNDER_NAME,
                    "email": FOUNDER_EMAIL,
                    "passwordHash": pw_hash,
                    "role": "founder",
                    "teamId": team_id,
                    "createdAt": utc_now(),
                }
            )
            print(f"Created founder: {FOUNDER_EMAIL}")
    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
