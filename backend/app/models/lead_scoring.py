from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr


class ScoringRule(MongoModel):
    event_type: str = Field(alias="eventType")
    points: int
    enabled: bool = True
    label: str = ""


class LeadScoringConfig(MongoModel):
    client_id: ObjectIdStr | None = Field(default=None, alias="clientId")
    rules: list[ScoringRule] = Field(default_factory=list)


class LeadScoringConfigRead(LeadScoringConfig):
    id: ObjectIdStr | None = Field(default=None, alias="_id")


class LeadScoringConfigUpdate(MongoModel):
    rules: list[ScoringRule]
