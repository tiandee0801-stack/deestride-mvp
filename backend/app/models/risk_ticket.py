from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RiskTicket(SQLModel, table=True):
    __tablename__ = "risk_ticket"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    source_type: str = ""
    source_id: int = Field(default=0)
    title: str = ""
    description: Optional[str] = None
    risk_level: str = Field(default="medium")
    status: str = Field(default="open")
    assigned_to: Optional[str] = None
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)
