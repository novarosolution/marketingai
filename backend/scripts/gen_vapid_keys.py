#!/usr/bin/env python3
"""Generate VAPID keys for web push. Add output to backend .env"""

try:
    from py_vapid import Vapid

    v = Vapid()
    v.generate_keys()
    pub = v.public_key.decode() if isinstance(v.public_key, bytes) else str(v.public_key)
    priv = v.private_key.decode() if isinstance(v.private_key, bytes) else str(v.private_key)
    print(f"VAPID_PUBLIC_KEY={pub}")
    print(f"VAPID_PRIVATE_KEY={priv}")
except ImportError:
    print("Install pywebpush first: pip install pywebpush")
