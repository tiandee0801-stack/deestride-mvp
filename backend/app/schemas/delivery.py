from enum import Enum
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints

from backend.app.schemas.camps import Camp, UtcTimestamp


class FeedbackPhase(str, Enum):
    T0 = "T0"
    T1 = "T1"
    T2 = "T2"
    T3 = "T3"


class ReportDecision(str, Enum):
    COMPLETED = "completed"
    NEEDS_FOLLOW_UP = "needs_follow_up"
    PASS = "PASS"
    HOLD = "HOLD"
    REGRESS = "REGRESS"
    STOP = "STOP"


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lesson_id: int | None = None
    request_id: UUID | None = None
    title: Title
    instructions: Notes


class FeedbackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    occurred_at: AwareDatetime
    notes: Notes


class ReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: ReportDecision
    summary: Notes


class LessonRead(BaseModel):
    id: int
    camp: Camp
    title: str
    body: str
    version: int
    completed_at: UtcTimestamp | None


class FeedbackRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    phase: FeedbackPhase
    occurred_at: UtcTimestamp
    submitted_at: UtcTimestamp
    notes: str
    revision: int


class ReportRead(BaseModel):
    version: int
    decision: ReportDecision
    summary: str
    created_at: UtcTimestamp
    is_current: bool
    feedback: list[FeedbackRead]


class TaskRead(BaseModel):
    id: int
    lesson_id: int | None
    lesson_title: str | None
    lesson_version: int | None
    camp: Camp
    title: str
    instructions: str
    assigned_at: UtcTimestamp
    can_submit: bool
    can_review: bool
    allows_limited_calf: bool
    feedback: list[FeedbackRead]
    reports: list[ReportRead]


class DeliveryRead(BaseModel):
    learner_id: int
    can_assign_task: bool
    can_assign_personal_task: bool
    lessons: list[LessonRead]
    tasks: list[TaskRead]
