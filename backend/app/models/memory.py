"""Long-term AI memory — user, client, and agency scoped."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

MemoryScope = Literal["user", "client", "agency"]
MemorySource = Literal["chat", "explicit", "inferred", "action"]
MemoryStatus = Literal["active", "archived", "deleted"]


class MemoryRecallItem(MongoModel):
    id: str = Field(alias="_id")
    content: str
    scope: MemoryScope
    source: MemorySource = "chat"
    importance: float = 0.5
    pinned: bool = False
    client_id: str | None = Field(default=None, alias="clientId")


class MemoryCreate(MongoModel):
    content: str = Field(min_length=3, max_length=2000)
    scope: MemoryScope = "client"
    client_id: str | None = Field(default=None, alias="clientId")
    source: MemorySource = "explicit"
    importance: float = Field(default=0.7, ge=0.0, le=1.0)
    pinned: bool = False


class MemoryUpdate(MongoModel):
    content: str | None = Field(default=None, min_length=3, max_length=2000)
    importance: float | None = Field(default=None, ge=0.0, le=1.0)
    pinned: bool | None = None
    status: MemoryStatus | None = None


class MemoryRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    content: str
    scope: MemoryScope
    source: MemorySource
    importance: float = 0.5
    confidence: float = 0.8
    pinned: bool = False
    status: MemoryStatus = "active"
    client_id: str | None = Field(default=None, alias="clientId")
    user_id: str | None = Field(default=None, alias="userId")
    use_count: int = Field(default=0, alias="useCount")
    last_used_at: datetime | None = Field(default=None, alias="lastUsedAt")
    conflict_with: str | None = Field(default=None, alias="conflictWith")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    updated_at: datetime = Field(alias="updatedAt", default_factory=utc_now)


class MemoryListResponse(MongoModel):
    items: list[MemoryRead]
    total: int
    page: int
    page_size: int = Field(alias="pageSize")
    conflicts: list[dict] = Field(default_factory=list)
