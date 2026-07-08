from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.analytics import RangeKey
from app.models.common import MongoModel, ObjectIdStr, utc_now

WidgetType = Literal["kpi", "chart", "table", "funnel"]


class DashboardWidget(MongoModel):
    id: str
    type: WidgetType
    title: str = ""
    config: dict[str, Any] = Field(default_factory=dict)


class DashboardLayoutItem(MongoModel):
    i: str
    x: int = 0
    y: int = 0
    w: int = 6
    h: int = 2


class CustomDashboardBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str = "My Dashboard"
    widgets: list[DashboardWidget] = Field(default_factory=list)
    layout: list[DashboardLayoutItem] = Field(default_factory=list)
    default_range: RangeKey = Field(default="30d", alias="defaultRange")
    visible_to_client: bool = Field(default=False, alias="visibleToClient")


class CustomDashboardCreate(CustomDashboardBase):
    pass


class CustomDashboardUpdate(MongoModel):
    name: str | None = None
    widgets: list[DashboardWidget] | None = None
    layout: list[DashboardLayoutItem] | None = None
    default_range: RangeKey | None = Field(default=None, alias="defaultRange")
    visible_to_client: bool | None = Field(default=None, alias="visibleToClient")


class CustomDashboardRead(CustomDashboardBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    updated_at: datetime = Field(alias="updatedAt", default_factory=utc_now)
