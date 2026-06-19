from datetime import datetime

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now


class RecordCommentCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    resource_type: str = Field(alias="resourceType")
    resource_id: str = Field(alias="resourceId")
    body: str = Field(min_length=1, max_length=4000)


class RecordCommentRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    resource_type: str = Field(alias="resourceType")
    resource_id: str = Field(alias="resourceId")
    body: str
    author_id: str = Field(alias="authorId")
    author_name: str = Field(alias="authorName")
    mentions: list[str] = Field(default_factory=list)
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
