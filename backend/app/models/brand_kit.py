from datetime import datetime

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now


class BrandLogo(MongoModel):
    url: str = ""
    label: str = "Primary"
    variant: str = "primary"


class BrandColor(MongoModel):
    name: str = ""
    hex: str = "#2A6BFF"


class BrandFont(MongoModel):
    name: str = ""
    family: str = "Inter"
    role: str = "body"


class BrandKitBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    logos: list[BrandLogo] = Field(default_factory=list)
    colors: list[BrandColor] = Field(default_factory=list)
    fonts: list[BrandFont] = Field(default_factory=list)
    voice: str = ""


class BrandKitUpdate(MongoModel):
    logos: list[BrandLogo] | None = None
    colors: list[BrandColor] | None = None
    fonts: list[BrandFont] | None = None
    voice: str | None = None


class BrandKitRead(BrandKitBase):
    id: ObjectIdStr = Field(alias="_id")
    updated_at: datetime = Field(alias="updatedAt", default_factory=utc_now)
