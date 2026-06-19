from datetime import datetime

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now


class AdCreativeRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    ad_set_id: ObjectIdStr = Field(alias="adSetId")
    external_id: str = Field(alias="externalId")
    name: str = ""
    status: str = "active"
    headline: str = ""
    body: str = ""
    cta: str = ""
    media_urls: list[str] = Field(default_factory=list, alias="mediaUrls")
    synced_at: datetime = Field(default_factory=utc_now, alias="syncedAt")
