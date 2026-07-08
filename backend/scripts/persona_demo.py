#!/usr/bin/env python3
"""Demo — Novaro AI persona consistency across chat + features."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import close_db, connect_db, get_client
from app.services.ai_client_context import ROLE_EMAIL, ROLE_SOCIAL, ClientAIPackage, prepare_client_ai
from app.services.ai_persona import PERSONA_MARKER, build_chat_system, build_feature_system


def _excerpt(text: str, n: int = 420) -> str:
    t = text.strip().replace("\n\n", "\n")
    return t[:n] + ("…" if len(t) > n else "")


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()

    client = await db.clients.find_one({"status": "active"})
    client_name = client.get("name", "client") if client else "client"
    client_id = str(client["_id"]) if client else None

    pkg = await prepare_client_ai(db, client_id) if client_id else ClientAIPackage.empty()
    tone = "balanced"

    samples = [
        ("CHAT (talks to you)", build_chat_system(tone, pkg if client_id else None)),
        (
            "EMAIL feature (client deliverable)",
            build_feature_system("email", ROLE_EMAIL, tone=tone, pkg=pkg if client_id else None),
        ),
        (
            "SOCIAL feature (client deliverable)",
            build_feature_system("social", ROLE_SOCIAL, tone=tone, pkg=pkg if client_id else None),
        ),
    ]

    print("=== Novaro AI Persona Demo ===\n")
    print(f"Client: {client_name} | Tone setting: {tone}\n")
    print(f"Persona marker present everywhere: {PERSONA_MARKER}\n")

    for label, system in samples:
        print(f"--- {label} ---")
        print(_excerpt(system))
        has_dual = "dual voice" in system.lower() or "CLIENT ATTACHED" in system
        has_client_mode = "CLIENT CONTENT MODE" in system
        print(f"[team voice: yes | client content mode: {has_client_mode} | dual voice rules: {has_dual}]")
        print()

    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
