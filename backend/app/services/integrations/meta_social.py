"""Meta (Facebook/Instagram) social publishing OAuth + API."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlencode

import httpx
from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.crypto import decrypt_token, encrypt_token
from app.services.integrations.base import new_state, pop_oauth_state, save_oauth_state
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

META_API = "https://graph.facebook.com/v21.0"
SCOPES = (
    "pages_show_list,pages_manage_posts,pages_read_engagement,"
    "instagram_basic,instagram_content_publish,business_management"
)


def _redirect_uri() -> str:
    return f"{settings.api_base_url.rstrip('/')}/api/social/accounts/meta/callback"


async def begin_meta_connect(
    db: AsyncIOMotorDatabase, client_id: str
) -> str:
    if not settings.meta_app_id:
        raise HTTPException(
            status_code=503,
            detail="META_APP_ID not configured — using mock connect in dev",
        )
    state = new_state()
    await save_oauth_state(
        db, state=state, client_id=client_id, provider="meta_social", account_id=""
    )
    params = urlencode(
        {
            "client_id": settings.meta_app_id,
            "redirect_uri": _redirect_uri(),
            "state": state,
            "scope": SCOPES,
            "response_type": "code",
        }
    )
    return f"https://www.facebook.com/v21.0/dialog/oauth?{params}"


async def handle_meta_callback(
    db: AsyncIOMotorDatabase, *, code: str, state: str
) -> dict[str, Any]:
    oauth = await pop_oauth_state(db, state)
    if oauth is None:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")

    client_id = oauth["clientId"]
    client_oid = parse_object_id(client_id)

    if not settings.meta_app_id or not settings.meta_app_secret:
        raise HTTPException(status_code=503, detail="Meta credentials not configured")

    async with httpx.AsyncClient(timeout=30) as client:
        token_resp = await client.get(
            f"{META_API}/oauth/access_token",
            params={
                "client_id": settings.meta_app_id,
                "client_secret": settings.meta_app_secret,
                "redirect_uri": _redirect_uri(),
                "code": code,
            },
        )
        if token_resp.status_code >= 400:
            raise HTTPException(status_code=400, detail=token_resp.text[:300])
        access_token = token_resp.json().get("access_token", "")

        pages_resp = await client.get(
            f"{META_API}/me/accounts",
            params={"access_token": access_token},
        )
        pages = pages_resp.json().get("data") or []

    now = utc_now()
    count = 0
    for page in pages:
        page_token = page.get("access_token", access_token)
        page_id = page.get("id", "")
        page_name = page.get("name", "Facebook Page")
        encrypted = encrypt_token(page_token)

        await db.social_accounts.update_one(
            {"clientId": client_oid, "platform": "fb", "pageId": page_id},
            {
                "$set": {
                    "displayName": page_name,
                    "externalId": page_id,
                    "accessToken": encrypted,
                    "status": "connected",
                    "connectedAt": now,
                },
                "$setOnInsert": {"clientId": client_oid, "platform": "fb"},
            },
            upsert=True,
        )
        count += 1

        ig_id = None
        async with httpx.AsyncClient(timeout=20) as client:
            ig_resp = await client.get(
                f"{META_API}/{page_id}",
                params={
                    "fields": "instagram_business_account",
                    "access_token": page_token,
                },
            )
            ig_data = ig_resp.json().get("instagram_business_account") or {}
            ig_id = ig_data.get("id")

        if ig_id:
            await db.social_accounts.update_one(
                {
                    "clientId": client_oid,
                    "platform": "ig",
                    "igBusinessId": ig_id,
                },
                {
                    "$set": {
                        "displayName": f"{page_name} (IG)",
                        "externalId": ig_id,
                        "pageId": page_id,
                        "accessToken": encrypted,
                        "status": "connected",
                        "connectedAt": now,
                    },
                    "$setOnInsert": {"clientId": client_oid, "platform": "ig"},
                },
                upsert=True,
            )
            count += 1

    return {"clientId": client_id, "accountsConnected": count}


async def _account_token(db: AsyncIOMotorDatabase, account: dict) -> str:
    token = account.get("accessToken", "")
    if not token:
        return ""
    try:
        return decrypt_token(token)
    except Exception:
        return ""


async def publish_to_meta(
    db: AsyncIOMotorDatabase, *, account: dict, content: str, media: list[dict]
) -> str:
    platform = account.get("platform")
    token = await _account_token(db, account)
    if not token and not settings.meta_app_id:
        logger.info("Mock publish to %s: %s", platform, content[:80])
        return f"mock-{platform}-{ObjectId()}"

    if not token:
        raise ValueError("Account token missing or expired")

    async with httpx.AsyncClient(timeout=60) as client:
        if platform == "fb":
            page_id = account.get("pageId") or account.get("externalId")
            payload: dict[str, Any] = {"message": content, "access_token": token}
            if media and media[0].get("url"):
                payload["link"] = media[0]["url"]
            res = await client.post(f"{META_API}/{page_id}/feed", data=payload)
            if res.status_code >= 400:
                raise ValueError(res.text[:400])
            return res.json().get("id", "")

        if platform == "ig":
            ig_id = account.get("igBusinessId") or account.get("externalId")
            if media and media[0].get("url"):
                container = await client.post(
                    f"{META_API}/{ig_id}/media",
                    data={
                        "image_url": media[0]["url"],
                        "caption": content,
                        "access_token": token,
                    },
                )
                if container.status_code >= 400:
                    raise ValueError(container.text[:400])
                creation_id = container.json().get("id")
                pub = await client.post(
                    f"{META_API}/{ig_id}/media_publish",
                    data={"creation_id": creation_id, "access_token": token},
                )
                if pub.status_code >= 400:
                    raise ValueError(pub.text[:400])
                return pub.json().get("id", "")
            raise ValueError("Instagram posts require at least one image")

    raise ValueError(f"Unsupported platform: {platform}")


async def fetch_page_engagement(
    db: AsyncIOMotorDatabase, *, account: dict, post_external_id: str
) -> dict[str, int]:
    token = await _account_token(db, account)
    if not token:
        return {"likes": 0, "comments": 0, "shares": 0, "impressions": 0, "reach": 0}

    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.get(
            f"{META_API}/{post_external_id}",
            params={
                "fields": "likes.summary(true),comments.summary(true),shares,insights.metric(post_impressions,post_reach)",
                "access_token": token,
            },
        )
    if res.status_code >= 400:
        return {"likes": 0, "comments": 0, "shares": 0, "impressions": 0, "reach": 0}
    data = res.json()
    likes = (data.get("likes") or {}).get("summary", {}).get("total_count", 0)
    comments = (data.get("comments") or {}).get("summary", {}).get("total_count", 0)
    shares = (data.get("shares") or {}).get("count", 0)
    impressions = reach = 0
    for ins in (data.get("insights") or {}).get("data") or []:
        if ins.get("name") == "post_impressions":
            impressions = int((ins.get("values") or [{}])[0].get("value", 0))
        if ins.get("name") == "post_reach":
            reach = int((ins.get("values") or [{}])[0].get("value", 0))
    return {
        "likes": likes,
        "comments": comments,
        "shares": shares,
        "impressions": impressions,
        "reach": reach,
    }


async def fetch_inbox_items(
    db: AsyncIOMotorDatabase, *, account: dict, limit: int = 20
) -> list[dict]:
    """Pull recent comments from page posts (Meta)."""
    token = await _account_token(db, account)
    client_oid = account["clientId"]
    account_id = account["_id"]
    platform = account.get("platform", "fb")
    items: list[dict] = []

    if not token:
        return items

    page_id = account.get("pageId") or account.get("externalId")
    async with httpx.AsyncClient(timeout=30) as client:
        posts = await client.get(
            f"{META_API}/{page_id}/posts",
            params={"fields": "id,message", "limit": 5, "access_token": token},
        )
        for post in posts.json().get("data") or []:
            comments = await client.get(
                f"{META_API}/{post['id']}/comments",
                params={
                    "fields": "id,message,from,created_time",
                    "limit": limit,
                    "access_token": token,
                },
            )
            for c in comments.json().get("data") or []:
                frm = c.get("from") or {}
                items.append(
                    {
                        "clientId": client_oid,
                        "accountId": account_id,
                        "platform": platform,
                        "type": "comment",
                        "externalId": c.get("id", ""),
                        "postId": post.get("id"),
                        "authorName": frm.get("name", "User"),
                        "authorHandle": frm.get("id", ""),
                        "body": c.get("message", ""),
                        "direction": "inbound",
                        "status": "unread",
                        "createdAt": utc_now(),
                    }
                )
    return items
