from datetime import datetime

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now


class PipelineBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    stages: list[str] = Field(default_factory=list)


class PipelineCreate(PipelineBase):
    pass


class PipelineUpdate(MongoModel):
    name: str | None = None
    stages: list[str] | None = None


class PipelineRead(PipelineBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
