"""Funnel payload and step-reference validation."""

from __future__ import annotations

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id

REQUIRES_REF = frozenset({"page", "form", "email", "wait", "condition"})


def validate_funnel_name(name: str | None) -> None:
    if name is not None and not name.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Funnel name is required",
        )


def validate_funnel_steps(steps: list[dict] | None) -> None:
    if steps is None:
        return
    if not steps:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one step is required",
        )
    for idx, step in enumerate(steps):
        if not step.get("id"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Step {idx + 1} is missing an id",
            )
        stype = step.get("type", "")
        ref = (step.get("ref") or "").strip()
        if stype in REQUIRES_REF and not ref:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Step {idx + 1} ({stype}) requires a reference",
            )


async def validate_step_refs(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    steps: list[dict],
) -> None:
    """Ensure page slugs and form ids exist for the client."""
    cid = parse_object_id(client_id, "clientId")
    page_refs = {s.get("ref") for s in steps if s.get("type") == "page" and s.get("ref")}
    form_refs = {s.get("ref") for s in steps if s.get("type") == "form" and s.get("ref")}

    if page_refs:
        slugs: set[str] = set()
        async for doc in db.landing_pages.find({"clientId": cid}, {"slug": 1}):
            slugs.add(doc.get("slug", ""))
        missing = page_refs - slugs
        if missing:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Unknown landing page slug(s): {', '.join(sorted(missing))}",
            )

    if form_refs:
        form_ids: set[str] = set()
        async for doc in db.forms.find({"clientId": cid}):
            form_ids.add(str(doc["_id"]))
        missing = form_refs - form_ids
        if missing:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="One or more form references do not exist for this client",
            )
