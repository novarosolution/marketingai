#!/usr/bin/env python3
"""Print fresh secrets for backend/.env — paste into your local .env only."""

from __future__ import annotations

import secrets

from cryptography.fernet import Fernet


def main() -> None:
    jwt = secrets.token_urlsafe(64)
    refresh = secrets.token_urlsafe(64)
    fernet = Fernet.generate_key().decode()

    print("# Paste these into backend/.env (never commit .env)\n")
    print(f"JWT_SECRET={jwt}")
    print(f"JWT_REFRESH_SECRET={refresh}")
    print(f"ENCRYPTION_KEY={fernet}")
    print("\n# Optional — WhatsApp/Meta webhook verify token (pick any random string):")
    print(f"META_WEBHOOK_VERIFY_TOKEN={secrets.token_urlsafe(24)}")
    print(f"WHATSAPP_VERIFY_TOKEN={secrets.token_urlsafe(24)}")


if __name__ == "__main__":
    main()
