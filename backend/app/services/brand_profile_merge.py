"""Deep-merge brand profile updates onto existing client documents."""

from __future__ import annotations

from typing import Any


def merge_brand_profile(current: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = dict(current or {})
    for key, value in incoming.items():
        if value is None:
            continue
        if key in ("voice", "goals") and isinstance(value, dict):
            nested = dict(merged.get(key) or {})
            nested.update({k: v for k, v in value.items() if v is not None})
            merged[key] = nested
        else:
            merged[key] = value
    return merged
