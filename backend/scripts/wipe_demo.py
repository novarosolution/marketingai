#!/usr/bin/env python3
"""Remove seeded demo clients and all child records.

Usage:
  python scripts/wipe_demo.py --dry-run          # preview only
  python scripts/wipe_demo.py                    # backup + delete (dev/staging)
  ENV=prod python scripts/wipe_demo.py --i-understand  # prod (explicit flag required)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Allow `python scripts/wipe_demo.py` from backend/
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bson import ObjectId
from pymongo.errors import ServerSelectionTimeoutError

from app.config import settings
from app.db import close_db, connect_db, get_client
from app.services.demo_clients import CLIENT_SCOPED_COLLECTIONS, DEMO_CLIENT_NAMES

BACKUP_DIR = Path(__file__).resolve().parents[2] / "backups"


def _json_default(value: Any) -> Any:
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Not JSON serializable: {type(value)!r}")


async def _find_demo_clients(db) -> list[dict]:
    return await db.clients.find({"name": {"$in": list(DEMO_CLIENT_NAMES)}}).to_list(20)


async def _count_deletions(db, client_oids: list[ObjectId]) -> dict[str, int]:
    counts: dict[str, int] = {"clients": len(client_oids)}
    if not client_oids:
        return counts

    for coll_name, field in CLIENT_SCOPED_COLLECTIONS:
        coll = getattr(db, coll_name)
        counts[coll_name] = await coll.count_documents({field: {"$in": client_oids}})

    wf_ids = await db.workflows.distinct("_id", {"clientId": {"$in": client_oids}})
    counts["workflow_enrollments"] = await db.workflow_enrollments.count_documents(
        {"workflowId": {"$in": wf_ids}}
    )
    return counts


async def _write_backup(db, clients: list[dict], client_oids: list[ObjectId]) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = BACKUP_DIR / f"demo-wipe-backup-{stamp}.json"
    payload: dict[str, Any] = {
        "exportedAt": datetime.now(UTC).isoformat(),
        "demoClientNames": list(DEMO_CLIENT_NAMES),
        "clients": clients,
        "collections": {},
    }
    for coll_name, field in CLIENT_SCOPED_COLLECTIONS:
        coll = getattr(db, coll_name)
        docs = await coll.find({field: {"$in": client_oids}}).to_list(50_000)
        payload["collections"][coll_name] = docs

    wf_ids = await db.workflows.distinct("_id", {"clientId": {"$in": client_oids}})
    payload["collections"]["workflow_enrollments"] = await db.workflow_enrollments.find(
        {"workflowId": {"$in": wf_ids}}
    ).to_list(50_000)

    path.write_text(json.dumps(payload, default=_json_default, indent=2), encoding="utf-8")
    return path


async def _delete_demo(db, client_oids: list[ObjectId]) -> dict[str, int]:
    counts = await _count_deletions(db, client_oids)
    if not client_oids:
        return counts

    wf_ids = await db.workflows.distinct("_id", {"clientId": {"$in": client_oids}})
    await db.workflow_enrollments.delete_many({"workflowId": {"$in": wf_ids}})

    for coll_name, field in CLIENT_SCOPED_COLLECTIONS:
        coll = getattr(db, coll_name)
        await coll.delete_many({field: {"$in": client_oids}})

    await db.clients.delete_many({"_id": {"$in": client_oids}})
    return counts


def _print_plan(clients: list[dict], counts: dict[str, int]) -> None:
    print("\nDemo clients matched:")
    if not clients:
        print("  (none — nothing to wipe)")
        return
    for c in clients:
        print(f"  • {c.get('name')}  id={c['_id']}")

    print("\nRecords that would be deleted:")
    total = 0
    for name, n in sorted(counts.items()):
        if n:
            print(f"  {name:28} {n}")
            total += n
    print(f"\n  TOTAL                      {total}")


async def run(*, dry_run: bool, i_understand: bool) -> int:
    if settings.is_production() and not i_understand:
        print(
            "Refusing to wipe demo data when ENV=prod.\n"
            "Re-run with --i-understand if you are certain.",
            file=sys.stderr,
        )
        return 1

    await connect_db()
    db = get_client().get_default_database()

    try:
        clients = await _find_demo_clients(db)
        client_oids = [c["_id"] for c in clients]
        counts = await _count_deletions(db, client_oids)

        print(f"ENV={settings.env}  MONGODB_URI={settings.mongodb_uri}")
        _print_plan(clients, counts)

        if dry_run:
            print("\n--dry-run: no changes made.")
            return 0

        if not clients:
            print("\nNothing to delete.")
            return 0

        backup_path = await _write_backup(db, clients, client_oids)
        print(f"\nBackup written: {backup_path}")

        confirm = input("\nType DELETE to confirm removal of demo clients: ").strip()
        if confirm != "DELETE":
            print("Aborted.")
            return 1

        await _delete_demo(db, client_oids)
        print("\nDemo clients and child records deleted.")
        return 0
    finally:
        await close_db()


def main() -> None:
    parser = argparse.ArgumentParser(description="Remove Novaro seed demo clients")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List demo clients and counts without deleting",
    )
    parser.add_argument(
        "--i-understand",
        action="store_true",
        help="Required when ENV=prod",
    )
    args = parser.parse_args()

    try:
        raise SystemExit(asyncio.run(run(dry_run=args.dry_run, i_understand=args.i_understand)))
    except ServerSelectionTimeoutError as exc:
        raise SystemExit(
            "Could not connect to MongoDB. Start MongoDB or set MONGODB_URI."
        ) from exc


if __name__ == "__main__":
    main()
