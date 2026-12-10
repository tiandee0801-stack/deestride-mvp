from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TrainingLog(SQLModel, table=True):
    __tablename__ = "training_log"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    title: str = ""
    content: Optional[str] = None
    media_url: Optional[str] = None
    pain_before: Optional[int] = None
    pain_after: Optional[int] = None
    swelling_change: str = Field(default="none", max_length=32)
    instability_status: str = Field(default="none", max_length=32)
    completion_status: str = Field(default="completed", max_length=32)
    stage: str = Field(default="recover", max_length=32)
    created_at: datetime = Field(default_factory=_utc_now)
