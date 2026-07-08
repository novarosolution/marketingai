from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

AssetType = Literal["image", "video", "doc"]


class AssetBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    type: AssetType
    url: str
    thumbnail_url: str = Field(default="", alias="thumbnailUrl")
    name: str = ""
    tags: list[str] = Field(default_factory=list)
    folder: str = "general"
    mime_type: str = Field(default="", alias="mimeType")
    size_bytes: int = Field(default=0, alias="sizeBytes")
    vision_description: str = Field(default="", alias="visionDescription")
    vision_analyzed_at: datetime | None = Field(default=None, alias="visionAnalyzedAt")


class AssetCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    type: AssetType
    url: str
    name: str = ""
    tags: list[str] = Field(default_factory=list)
    folder: str = "general"


class AssetUpdate(MongoModel):
    name: str | None = None
    tags: list[str] | None = None
    folder: str | None = None


class AssetRead(AssetBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class VisionAnalyzeResponse(MongoModel):
    asset_id: str = Field(alias="assetId")
    vision_description: str = Field(alias="visionDescription")
    vision_analyzed_at: datetime = Field(alias="visionAnalyzedAt")


class FolderSummary(MongoModel):
    folder: str
    count: int
