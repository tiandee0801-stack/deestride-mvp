from datetime import datetime

from sqlalchemy import DateTime, UniqueConstraint
from sqlmodel import Field, SQLModel

from backend.app.models.camps import utc_now


class DeliveryLesson(SQLModel, table=True):
    __tablename__ = "delivery_lesson"
    __table_args__ = (UniqueConstraint("code", "version"),)

    id: int | None = Field(default=None, primary_key=True)
    code: str = Field(max_length=64)
    camp: str = Field(max_length=32)
    version: int = 1
    title: str = Field(max_length=160)
    body: str
    published: bool = True
    shared_with_return: bool = False
    allows_limited_calf: bool = False


class DeliveryLessonPublication(SQLModel, table=True):
    __tablename__ = "delivery_lesson_publication"

    lesson_id: int = Field(primary_key=True, foreign_key="delivery_lesson.id")
    source_reference: str
    source_version: str = Field(max_length=120)
    author: str = Field(max_length=160)
    reviewed_by: str = Field(max_length=160)
    reviewed_at: datetime = Field(sa_type=DateTime(timezone=True))
    approval_reference: str
    manifest_digest: str = Field(max_length=64)
    published_at: datetime = Field(default_factory=utc_now, sa_type=DateTime(timezone=True))


class DeliveryLessonCompletion(SQLModel, table=True):
    __tablename__ = "delivery_lesson_completion"

    learner_id: int = Field(primary_key=True, foreign_key="user.id")
    lesson_id: int = Field(primary_key=True, foreign_key="delivery_lesson.id")
    completed_at: datetime = Field(default_factory=utc_now, sa_type=DateTime(timezone=True))


class DeliveryTask(SQLModel, table=True):
    __tablename__ = "delivery_task"
    __table_args__ = (UniqueConstraint("learner_id", "coach_id", "request_id"),)

    id: int | None = Field(default=None, primary_key=True)
    learner_id: int = Field(foreign_key="user.id", index=True)
    coach_id: int = Field(foreign_key="user.id")
    request_id: str | None = Field(default=None, max_length=36)
    camp: str = Field(max_length=32)
    lesson_id: int | None = Field(default=None, foreign_key="delivery_lesson.id")
    lesson_title: str | None = Field(default=None, max_length=160)
    lesson_version: int | None = None
    title: str = Field(max_length=160)
    instructions: str
    allows_limited_calf: bool = False
    assigned_at: datetime = Field(default_factory=utc_now, sa_type=DateTime(timezone=True))
    evidence_revision: int = 0


class DeliveryFeedback(SQLModel, table=True):
    __tablename__ = "delivery_feedback"

    task_id: int = Field(primary_key=True, foreign_key="delivery_task.id")
    phase: str = Field(primary_key=True, max_length=2)
    revision: int = Field(primary_key=True)
    occurred_at: datetime = Field(sa_type=DateTime(timezone=True))
    occurred_offset_minutes: int = 0
    submitted_at: datetime = Field(default_factory=utc_now, sa_type=DateTime(timezone=True))
    notes: str


class DeliveryReport(SQLModel, table=True):
    __tablename__ = "delivery_report"

    task_id: int = Field(primary_key=True, foreign_key="delivery_task.id")
    version: int = Field(primary_key=True)
    coach_id: int = Field(foreign_key="user.id")
    decision: str = Field(max_length=24)
    summary: str
    evidence_revision: int
    feedback_revisions: str
    created_at: datetime = Field(default_factory=utc_now, sa_type=DateTime(timezone=True))
