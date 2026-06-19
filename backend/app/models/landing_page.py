from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

BlockType = Literal["hero", "text", "image", "form", "cta"]


class PageBlock(MongoModel):
    id: str
    type: BlockType
    props: dict[str, Any] = Field(default_factory=dict)


class PageTheme(MongoModel):
    primary_color: str = Field(default="#2A6BFF", alias="primaryColor")
    background: str = Field(default="#060B18")
    accent: str = Field(default="#22D3FF")
    font: str = "sans"
    ab_variant: Literal["A", "B"] | None = Field(default=None, alias="abVariant")
    ab_parent_id: ObjectIdStr | None = Field(default=None, alias="abParentId")


class LandingPageBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    slug: str
    blocks: list[PageBlock] = Field(default_factory=list)
    published: bool = False
    theme: PageTheme = Field(default_factory=PageTheme)
    form_id: ObjectIdStr | None = Field(default=None, alias="formId")


class LandingPageCreate(LandingPageBase):
    pass


class LandingPageUpdate(MongoModel):
    name: str | None = None
    slug: str | None = None
    blocks: list[PageBlock] | None = None
    published: bool | None = None
    theme: PageTheme | None = None
    form_id: ObjectIdStr | None = Field(default=None, alias="formId")


class LandingPageRead(LandingPageBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
