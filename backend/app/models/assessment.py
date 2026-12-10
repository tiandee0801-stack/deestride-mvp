from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Assessment(SQLModel, table=True):
    __tablename__ = "assessment"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    assessment_type: str = ""
    score: Optional[int] = None
    result_summary: Optional[str] = None
    risk_flag: bool = Field(default=False)
    created_at: datetime = Field(default_factory=_utc_now)
