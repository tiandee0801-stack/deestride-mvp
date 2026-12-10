from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TrainingVideo(SQLModel, table=True):
    __tablename__ = "training_video"

    id: str = Field(primary_key=True)
    task_id: int = Field(foreign_key="delivery_task.id", index=True)
    learner_id: int = Field(foreign_key="user.id", index=True)
    media_type: str
    side: str | None = None
    status: str = "manual"
    duration_seconds: float
    run_id: str | None = None
    lease_until: int | None = None
    result_json: str | None = None
    uploaded_at: datetime = Field(default_factory=utc_now)
    deleted_at: datetime | None = None
