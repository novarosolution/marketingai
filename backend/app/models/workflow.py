from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

TriggerType = Literal[
    "form_submit",
    "tag_added",
    "stage_change",
    "new_contact",
    "datetime",
    "webhook",
]

StepType = Literal["action", "delay", "condition", "branch"]

ActionType = Literal[
    "send_email",
    "send_sms",
    "send_whatsapp",
    "add_tag",
    "remove_tag",
    "change_stage",
    "create_task",
    "notify_team",
    "call_webhook",
]

EnrollmentStatus = Literal["active", "waiting", "completed", "failed", "cancelled"]


class WorkflowTrigger(MongoModel):
    type: TriggerType
    config: dict[str, Any] = Field(default_factory=dict)


class WorkflowStep(MongoModel):
    id: str
    type: StepType
    label: str = ""
    config: dict[str, Any] = Field(default_factory=dict)


class WorkflowBase(MongoModel):
    client_id: ObjectIdStr = Field(alias="clientId")
    name: str
    trigger: WorkflowTrigger
    steps: list[WorkflowStep] = Field(default_factory=list)
    active: bool = False


class WorkflowCreate(WorkflowBase):
    pass


class WorkflowUpdate(MongoModel):
    name: str | None = None
    trigger: WorkflowTrigger | None = None
    steps: list[WorkflowStep] | None = None
    active: bool | None = None


class WorkflowRead(WorkflowBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    enrollment_count: int = Field(default=0, alias="enrollmentCount")
    active_enrollments: int = Field(default=0, alias="activeEnrollments")


class WorkflowEnrollmentRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    workflow_id: str = Field(alias="workflowId")
    client_id: str = Field(alias="clientId")
    contact_id: str | None = Field(default=None, alias="contactId")
    status: EnrollmentStatus
    current_step_index: int = Field(alias="currentStepIndex")
    resume_at: datetime | None = Field(default=None, alias="resumeAt")
    started_at: datetime = Field(alias="startedAt")
    updated_at: datetime = Field(alias="updatedAt")
    completed_at: datetime | None = Field(default=None, alias="completedAt")
    logs: list[str] = Field(default_factory=list)
