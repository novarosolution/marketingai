"""Brand kit context for AI prompts."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id


async def get_brand_kit(db: AsyncIOMotorDatabase, client_id: str) -> dict | None:
    doc = await db.brand_kits.find_one({"clientId": parse_object_id(client_id)})
    return doc


def format_brand_context(kit: dict | None) -> str:
    if not kit:
        return ""
    parts: list[str] = ["Brand kit:"]
    if kit.get("voice"):
        parts.append(f"Voice/tone: {kit['voice']}")
    colors = kit.get("colors") or []
    if colors:
        parts.append(
            "Colors: "
            + ", ".join(f"{c.get('name', '?')} {c.get('hex', '')}" for c in colors[:6])
        )
    fonts = kit.get("fonts") or []
    if fonts:
        parts.append(
            "Fonts: "
            + ", ".join(f"{f.get('role', 'body')}: {f.get('family', f.get('name', ''))}" for f in fonts[:4])
        )
    return "\n".join(parts)
