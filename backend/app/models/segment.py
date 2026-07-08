from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

SegmentRuleOp = Literal["eq", "neq", "contains", "gte", "lte", "in"]


class SegmentRule(MongoModel):
    field: str
    op: SegmentRuleOp = "eq"
    value: str = ""


class SegmentBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    rules: list[SegmentRule] = Field(default_factory=list)


class SegmentCreate(SegmentBase):
    pass


class SegmentUpdate(MongoModel):
    name: str | None = None
    rules: list[SegmentRule] | None = None


class SegmentRead(SegmentBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class SegmentPreview(MongoModel):
    segment_id: str = Field(alias="segmentId")
    count: int
    sample_emails: list[str] = Field(default_factory=list, alias="sampleEmails")
