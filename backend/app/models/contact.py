from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

LifecycleStage = Literal["lead", "mql", "sql", "customer", "lost"]


class ContactBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    email: str = ""
    phone: str = ""
    whatsapp: str = ""
    source: str = ""
    tags: list[str] = Field(default_factory=list)
    lifecycle_stage: LifecycleStage = Field(default="lead", alias="lifecycleStage")
    score: int = 0
    owner_id: ObjectIdStr | None = Field(default=None, alias="ownerId")
    last_activity_at: datetime | None = Field(default=None, alias="lastActivityAt")
    custom_fields: dict[str, Any] = Field(default_factory=dict, alias="customFields")


class ContactCreate(ContactBase):
    pass


class ContactUpdate(MongoModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    whatsapp: str | None = None
    source: str | None = None
    tags: list[str] | None = None
    lifecycle_stage: LifecycleStage | None = Field(default=None, alias="lifecycleStage")
    score: int | None = None
    owner_id: ObjectIdStr | None = Field(default=None, alias="ownerId")
    custom_fields: dict[str, Any] | None = Field(default=None, alias="customFields")


class ContactRead(ContactBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)


class ContactImportResult(MongoModel):
    imported: int
    skipped: int = 0
    updated: int = 0
    errors: list[str] = Field(default_factory=list)
    headers: list[str] = Field(default_factory=list)
    mapping_used: dict[str, str] = Field(default_factory=dict, alias="mappingUsed")


class ScoreEventRequest(MongoModel):
    event_type: str = Field(alias="eventType")
    meta: dict[str, Any] = Field(default_factory=dict)


FieldType = Literal["text", "number", "date", "select", "boolean"]


class ContactFieldDefinition(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    key: str
    label: str
    field_type: FieldType = Field(default="text", alias="fieldType")
    options: list[str] = Field(default_factory=list)
    required: bool = False


class ContactFieldDefinitionRead(ContactFieldDefinition):
    id: ObjectIdStr = Field(alias="_id")


class ContactMergeRequest(MongoModel):
    primary_id: str = Field(alias="primaryId")
    secondary_ids: list[str] = Field(alias="secondaryIds")


class ContactImportMappingRequest(MongoModel):
    client_id: str = Field(alias="clientId")
    column_map: dict[str, str] = Field(default_factory=dict, alias="columnMap")
    dedupe_by_email: bool = Field(default=True, alias="dedupeByEmail")
