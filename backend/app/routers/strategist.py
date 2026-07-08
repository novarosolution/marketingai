"""Strategist — research, transforms, conversation utilities."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import Field

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import MongoModel, utc_now
from app.services.audit import log_audit
from app.services.strategist.research import export_research_pdf, run_deep_research
from app.services.strategist.transform import transform_message
from app.utils.crud import parse_object_id

router = APIRouter(prefix="/strategist", tags=["strategist"])


class ResearchRequest(MongoModel):
    topic: str = Field(min_length=3, max_length=2000)
    client_id: str | None = Field(default=None, alias="clientId")
    client_name: str = Field(default="", alias="clientName")
    save_to_client: bool = Field(default=True, alias="saveToClient")


class TransformRequest(MongoModel):
    text: str = Field(min_length=1, max_length=20000)
    action: str = Field(
        description="shorter|longer|professional|friendly|change_tone|translate_hi|translate_gu|regenerate"
    )
    client_id: str | None = Field(default=None, alias="clientId")
    tone: str | None = Field(default=None, description="Target tone when action=change_tone")


class CompareRequest(MongoModel):
    prompt: str = Field(min_length=1, max_length=4000)
    providers: list[str] = Field(default_factory=lambda: ["groq", "gemini", "bedrock"])
    client_id: str | None = Field(default=None, alias="clientId")


@router.post("/research")
async def strategist_research(
    payload: ResearchRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """SSE progress for deep web research report."""

    async def gen():
        yield f"data: {json.dumps({'progress': 'Searching web (multiple queries)…'})}\n\n"
        try:
            result = await run_deep_research(
                db,
                team_id=user["teamId"],
                client_id=payload.client_id,
                user_id=user.get("_id"),
                topic=payload.topic,
                client_name=payload.client_name,
            )
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc)[:200]})}\n\n"
            return

        yield f"data: {json.dumps({'progress': 'Synthesizing report…'})}\n\n"

        asset_id = None
        if payload.save_to_client and payload.client_id:
            pdf_bytes = export_research_pdf(
                title=f"Research: {payload.topic[:80]}",
                client_name=payload.client_name or "Client",
                report_markdown=result["reportMarkdown"],
                sources=result["sources"],
            )
            client_oid = parse_object_id(payload.client_id)
            from app.services.storage import upload_bytes

            safe_name = f"research-{payload.topic[:40].replace(' ', '-').replace('/', '-')}.pdf"
            pdf_url, storage_key = await upload_bytes(
                client_id=payload.client_id,
                filename=safe_name,
                content=pdf_bytes,
                mime_type="application/pdf",
                folder="research",
            )
            ins = await db.assets.insert_one(
                {
                    "clientId": client_oid,
                    "name": f"Research — {payload.topic[:60]}",
                    "type": "document",
                    "mimeType": "application/pdf",
                    "url": pdf_url,
                    "storageKey": storage_key,
                    "tags": ["research", "strategist"],
                    "meta": {
                        "topic": payload.topic,
                        "sourceCount": len(result["sources"]),
                        "knowledgeId": result.get("knowledgeId"),
                    },
                    "createdAt": utc_now(),
                }
            )
            asset_id = str(ins.inserted_id)

        done = {
            "done": True,
            "reportMarkdown": result["reportMarkdown"],
            "sources": result["sources"],
            "queriesRun": result["queriesRun"],
            "trace": result.get("trace"),
            "assetId": asset_id,
        }
        yield f"data: {json.dumps(done)}\n\n"

        await log_audit(
            db,
            user=user,
            action="create",
            resource="strategist_research",
            resource_id=payload.topic[:80],
            client_id=payload.client_id,
        )

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/research/export-pdf")
async def export_research(
    payload: ResearchRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    result = await run_deep_research(
        db,
        team_id=user["teamId"],
        client_id=payload.client_id,
        user_id=user.get("_id"),
        topic=payload.topic,
        client_name=payload.client_name,
    )
    pdf = export_research_pdf(
        title=f"Research: {payload.topic[:80]}",
        client_name=payload.client_name or "Client",
        report_markdown=result["reportMarkdown"],
        sources=result["sources"],
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="research-{payload.topic[:30].replace(" ", "-")}.pdf"'},
    )


@router.post("/transform")
async def strategist_transform(
    payload: TransformRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    text, trace = await transform_message(
        db,
        team_id=user["teamId"],
        client_id=payload.client_id,
        user_id=user.get("_id"),
        text=payload.text,
        action=payload.action,
        tone=payload.tone,
    )
    return {"text": text, "trace": trace}


@router.post("/compare")
async def strategist_compare(
    payload: CompareRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from app.services.ai_compare import compare_text_models

    data = await compare_text_models(
        db,
        team_id=user["teamId"],
        client_id=payload.client_id,
        prompt=payload.prompt,
        providers=payload.providers,
        user_id=user.get("_id"),
    )
    return data
