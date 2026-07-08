from datetime import datetime

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now


class TeamBase(MongoModel):
    name: str


class TeamCreate(TeamBase):
    pass


class TeamRead(TeamBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
