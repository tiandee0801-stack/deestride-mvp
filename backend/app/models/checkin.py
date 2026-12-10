from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Checkin(SQLModel, table=True):
    __tablename__ = "checkin"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    training_day: int = Field(default=0)
    pain_score: Optional[int] = None
    mood: Optional[str] = None
    note: Optional[str] = None
    risk_level: str = Field(default="normal")
    checkin_date: str = Field(default="", max_length=32)
    created_at: datetime = Field(default_factory=_utc_now)
