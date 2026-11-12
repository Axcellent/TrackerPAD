from datetime import date, datetime, timezone
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, field_serializer
from typing import Literal

Priority = Literal["high", "medium", "low"]
SystemPriority = Literal["red", "yellow", "green"]
WorkspaceRole = Literal["owner", "moderator", "participant", "user"]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)
    timezone: str | None = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(ORMModel):
    id: int
    email: EmailStr
    display_name: str
    timezone: str
    experience: int = 0
    rank_level: int = 1


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    icon: str = "layers"
    color: str = "#64748b"


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    icon: str | None = None
    color: str | None = None


class WorkspaceOut(ORMModel):
    id: int
    name: str
    icon: str
    color: str
    owner_id: int
    is_default: bool
    my_role: str | None = None


class JoinIn(BaseModel):
    code: str = Field(min_length=6, max_length=48)


class WorkspaceMemberRoleUpdate(BaseModel):
    role: Literal["moderator", "participant", "user"]


class SectionMemberRoleUpdate(BaseModel):
    role: Literal["participant", "user"]


class InviteOut(BaseModel):
    code: str
    invite_url: str
    uses: int


class SectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    icon: str = "folder"
    color: str = "#64748b"


class SectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    icon: str | None = None
    color: str | None = None
    position: int | None = None


class SectionOut(ORMModel):
    id: int
    workspace_id: int
    name: str
    icon: str
    color: str
    position: int


class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    color: str = "#94a3b8"


class TagOut(ORMModel):
    id: int
    workspace_id: int
    name: str
    color: str


class TaskCreate(BaseModel):
    section_id: int
    title: str = Field(min_length=1, max_length=240)
    description_md: str = ""
    user_priority: Priority = "medium"
    complexity: int = Field(default=3, ge=1, le=5)
    estimated_minutes: int = Field(default=60, ge=0, le=100000)
    deadline: date | None = None
    curator_id: int | None = None
    assignee_id: int | None = None
    tag_ids: list[int] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    section_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description_md: str | None = None
    user_priority: Priority | None = None
    complexity: int | None = Field(default=None, ge=1, le=5)
    estimated_minutes: int | None = Field(default=None, ge=0, le=100000)
    deadline: date | None = None
    curator_id: int | None = None
    assignee_id: int | None = None
    position: int | None = None
    tag_ids: list[int] | None = None


class SubtaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    estimated_minutes: int = Field(default=0, ge=0, le=100000)


class SubtaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    estimated_minutes: int | None = Field(default=None, ge=0, le=100000)
    completed: bool | None = None
    position: int | None = None


class SubtaskOut(ORMModel):
    id: int
    task_id: int
    title: str
    completed: bool
    estimated_minutes: int
    position: int


class TaskOut(BaseModel):
    id: int
    workspace_id: int
    section_id: int
    title: str
    description_md: str
    completed: bool
    created_by: int
    curator_id: int | None
    assignee_id: int | None
    user_priority: str
    system_priority: str
    complexity: int
    estimated_minutes: int
    calculated_minutes: int
    spent_seconds: int
    deadline: date | None
    position: int
    subtasks: list[SubtaskOut] = Field(default_factory=list)
    tags: list[TagOut] = Field(default_factory=list)
    workspace_name: str | None = None
    section_name: str | None = None
    completed_subtasks: int = 0
    total_subtasks: int = 0


class TimerStartIn(BaseModel):
    task_id: int
    subtask_id: int | None = None
    mode: Literal["countdown", "stopwatch"] = "stopwatch"
    planned_seconds: int | None = Field(default=None, ge=1, le=86400)


class ManualEntryIn(BaseModel):
    task_id: int
    subtask_id: int | None = None
    started_at: datetime
    ended_at: datetime
    note: str = Field(default="", max_length=500)

    @field_validator("ended_at")
    @classmethod
    def end_after_start(cls, value: datetime, info):
        start = info.data.get("started_at")
        if start and value <= start:
            raise ValueError("ended_at must be later than started_at")
        return value


class TimerOut(BaseModel):
    id: int
    task_id: int
    subtask_id: int | None
    mode: str
    started_at: datetime
    planned_seconds: int | None
    elapsed_seconds: int
    remaining_seconds: int | None


class TimeEntryOut(ORMModel):
    id: int
    task_id: int
    subtask_id: int | None
    user_id: int
    started_at: datetime
    ended_at: datetime
    local_date: date
    duration_seconds: int
    source: str
    note: str
    user: UserOut

    @field_serializer("started_at", "ended_at")
    def serialize_utc(self, value: datetime) -> datetime:
        # Legacy SQLite values may be naive; persisted timestamps are UTC.
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
