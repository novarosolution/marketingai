from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

AuditAction = Literal[
    "create",
    "update",
    "delete",
    "import",
    "connect",
    "disconnect",
    "execute",
    "send",
    "approve",
    "reject",
]


class AuditLogRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    user_id: ObjectIdStr = Field(alias="userId")
    action: AuditAction
    resource: str
    resource_id: str = Field(alias="resourceId")
    client_id: ObjectIdStr | None = Field(default=None, alias="clientId")
    meta: dict[str, Any] = Field(default_factory=dict)
    at: datetime = Field(default_factory=utc_now)


class AuditLogEnriched(AuditLogRead):
    user_name: str = Field(default="", alias="userName")
