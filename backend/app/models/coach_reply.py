from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CoachReply(SQLModel, table=True):
    __tablename__ = "coach_reply"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    related_type: str = ""
    related_id: int = Field(default=0)
    content: str = ""
    coach_name: str = ""
    created_at: datetime = Field(default_factory=_utc_now)
