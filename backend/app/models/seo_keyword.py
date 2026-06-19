from datetime import date, datetime

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now


class RankHistoryPoint(MongoModel):
    date: date
    rank: int


class SeoKeywordBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    keyword: str
    rank: int = 0
    change: int = 0
    volume: int = 0
    url: str = ""
    history: list[RankHistoryPoint] = Field(default_factory=list)


class SeoKeywordCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    keyword: str
    url: str = ""


class SeoKeywordRead(SeoKeywordBase):
    id: ObjectIdStr = Field(alias="_id")
    updated_at: datetime = Field(alias="updatedAt", default_factory=utc_now)
