"""Novaro Studio API — premium AI creation hub."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.ai import (
    StudioBatchRequest,
    StudioEnhancePromptRequest,
    StudioEnhancePromptResponse,
    StudioGenerateRequest,
    StudioGenerateResponse,
    StudioImageGenerateRequest,
    StudioImageGenerateResponse,
    StudioVideoGenerateRequest,
    StudioVideoGenerateResponse,
    StudioQuickEditRequest,
    StudioQuickEditResponse,
    StudioSendToRequest,
    StudioTemplateSaveRequest,
    StudioZipRequest,
    StudioExportTextRequest,
)
from app.services.ai_image import (
    download_image_bytes,
    generate_client_image,
    resolve_dimensions,
    upscale_and_save_asset,
)
from app.services.ai_video import generate_client_video
from app.services.ai_service import AIServiceError
from app.services.audit import log_audit
from app.services.client_access import assert_client_in_team
from app.services.studio_service import (
    batch_generate_captions,
    build_image_zip,
    enhance_image_prompt,
    export_text_content,
    generate_studio_content,
    list_history,
    list_templates,
    quick_edit_content,
    save_template,
    send_to_proposal,
    toggle_favorite,
)

router = APIRouter(prefix="/studio", tags=["studio"])


def _ai_http_error(exc: AIServiceError) -> HTTPException:
    return HTTPException(status_code=exc.status_code or 502, detail=str(exc))


@router.post("/generate", response_model=StudioGenerateResponse)
async def studio_generate_unified(
    payload: StudioGenerateRequest,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
) -> StudioGenerateResponse:
    await assert_client_in_team(db, user, payload.client_id)
    try:
        result = await generate_studio_content(
            db,
            client_id=payload.client_id,
            kind=payload.kind,
            topic=payload.topic,
            context=payload.context,
            platform=payload.platform,
            tone=payload.tone,
            long_form=payload.long_form,
            team_id=user["teamId"],
            user_id=user.get("_id"),
            forced_provider=payload.forced_provider if payload.forced_provider != "auto" else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc
    await log_audit(
        db, user=user, action="create", resource="studio_generations",
        resource_id=result.get("historyId", ""), client_id=payload.client_id,
        meta={"kind": payload.kind},
    )
    return StudioGenerateResponse.model_validate(result)


@router.post("/quick-edit", response_model=StudioQuickEditResponse)
async def studio_quick_edit(
    payload: StudioQuickEditRequest,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
) -> StudioQuickEditResponse:
    await assert_client_in_team(db, user, payload.client_id)
    try:
        result = await quick_edit_content(
            db,
            client_id=payload.client_id,
            text=payload.text,
            action=payload.action,
            tone=payload.tone,
            target_lang=payload.target_lang,
            team_id=user["teamId"],
            user_id=user.get("_id"),
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc
    return StudioQuickEditResponse.model_validate(result)


@router.post("/enhance-prompt", response_model=StudioEnhancePromptResponse)
async def studio_enhance_prompt(
    payload: StudioEnhancePromptRequest,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
) -> StudioEnhancePromptResponse:
    await assert_client_in_team(db, user, payload.client_id)
    try:
        result = await enhance_image_prompt(
            db,
            client_id=payload.client_id,
            brief=payload.brief,
            style=payload.style,
            team_id=user["teamId"],
            user_id=user.get("_id"),
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc
    return StudioEnhancePromptResponse.model_validate(result)


@router.post("/generate-image", response_model=StudioImageGenerateResponse)
async def studio_generate_image(
    payload: StudioImageGenerateRequest,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
) -> StudioImageGenerateResponse:
    await assert_client_in_team(db, user, payload.client_id)
    width, height = resolve_dimensions(payload.aspect_ratio, payload.width, payload.height)
    brief = payload.prompt or payload.brief or "On-brand social media image"
    try:
        result = await generate_client_image(
            db,
            client_id=payload.client_id,
            brief=brief,
            team_id=user["teamId"],
            user_id=user.get("_id"),
            width=width,
            height=height,
            negative_prompt=payload.negative_prompt,
            style=payload.style,
            seed=payload.seed,
            variation_count=payload.variation_count,
            brand_overlay=payload.brand_overlay,
            skip_enhance=payload.skip_enhance or bool(payload.prompt),
            upscale=payload.upscale,
            premium=payload.premium,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc
    await log_audit(
        db, user=user, action="create", resource="assets",
        resource_id=result["assetId"], client_id=payload.client_id,
        meta={"source": "studio_image", "provider": result["imageProvider"]},
    )
    return StudioImageGenerateResponse.model_validate(result)


@router.post("/generate-video", response_model=StudioVideoGenerateResponse)
async def studio_generate_video(
    payload: StudioVideoGenerateRequest,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
) -> StudioVideoGenerateResponse:
    await assert_client_in_team(db, user, payload.client_id)
    try:
        result = await generate_client_video(
            db,
            client_id=payload.client_id,
            prompt=payload.prompt,
            team_id=user["teamId"],
            user_id=user.get("_id"),
            duration=payload.duration,
            aspect_ratio=payload.aspect_ratio,
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc
    await log_audit(
        db,
        user=user,
        action="create",
        resource="assets",
        resource_id=result["assetId"],
        client_id=payload.client_id,
        meta={"source": "studio_video", "provider": result["videoProvider"]},
    )
    return StudioVideoGenerateResponse.model_validate(result)


@router.get("/history")
async def studio_history(
    client_id: str = Query(..., alias="clientId"),
    q: str = "",
    kind: str | None = None,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
):
    await assert_client_in_team(db, user, client_id)
    return await list_history(db, client_id=client_id, q=q, kind=kind)


@router.post("/history/{history_id}/favorite")
async def studio_favorite(
    history_id: str,
    favorite: bool = True,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
):
    await toggle_favorite(db, history_id, favorite)
    return {"ok": True}


@router.get("/templates")
async def studio_templates(
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
):
    await assert_client_in_team(db, user, client_id)
    return await list_templates(db, client_id=client_id, team_id=user["teamId"])


@router.post("/templates")
async def studio_save_template(
    payload: StudioTemplateSaveRequest,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
):
    await assert_client_in_team(db, user, payload.client_id)
    return await save_template(
        db,
        client_id=payload.client_id,
        team_id=user["teamId"],
        user_id=user.get("_id"),
        name=payload.name,
        kind=payload.kind,
        settings=payload.settings,
    )


@router.post("/batch")
async def studio_batch(
    payload: StudioBatchRequest,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
):
    await assert_client_in_team(db, user, payload.client_id)
    try:
        return await batch_generate_captions(
            db,
            client_id=payload.client_id,
            topics=payload.topics,
            platform=payload.platform,
            team_id=user["teamId"],
            user_id=user.get("_id"),
        )
    except AIServiceError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/send-to")
async def studio_send_to(
    payload: StudioSendToRequest,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
):
    await assert_client_in_team(db, user, payload.client_id)
    doc = await send_to_proposal(
        db,
        client_id=payload.client_id,
        destination=payload.destination,
        content=payload.content,
        asset_ids=payload.asset_ids,
        user=user,
    )
    return {"proposalId": doc["_id"], "status": "pending", "requiresApproval": True}


@router.post("/export-text")
async def studio_export_text(
    payload: StudioExportTextRequest,
    user: dict = Depends(require_role("member")),
):
    data, mime, filename = export_text_content(payload.content, payload.fmt)
    return Response(
        content=data,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/upscale-image/{asset_id}")
async def studio_upscale_image(
    asset_id: str,
    client_id: str = Query(..., alias="clientId"),
    scale: float = Query(2.0, ge=1.0, le=2.0),
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
):
    await assert_client_in_team(db, user, client_id)
    try:
        result = await upscale_and_save_asset(
            db,
            asset_id=asset_id,
            client_id=client_id,
            team_id=user["teamId"],
            user_id=user.get("_id"),
            scale=scale,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@router.get("/download-image/{asset_id}")
async def studio_download_image(
    asset_id: str,
    fmt: str = Query("png", pattern="^(png|jpg|webp)$"),
    scale: float = Query(1.0, ge=1.0, le=2.0),
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
):
    try:
        data, mime = await download_image_bytes(db, asset_id, fmt=fmt, resolution_scale=scale)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="studio-{asset_id}.{fmt}"'},
    )


@router.post("/download-zip")
async def studio_download_zip(
    payload: StudioZipRequest,
    user: dict = Depends(require_role("member")),
    db=Depends(get_db),
):
    asset_ids = payload.asset_ids
    fmt = payload.fmt or "png"
    files: list[tuple[str, bytes]] = []
    for aid in asset_ids[:8]:
        try:
            data, _ = await download_image_bytes(db, aid, fmt=fmt)
            files.append((f"studio-{aid}.{fmt}", data))
        except Exception:
            continue
    if not files:
        raise HTTPException(status_code=400, detail="No images to zip")
    zdata = build_image_zip(files)
    return Response(
        content=zdata,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="studio-images.zip"'},
    )
