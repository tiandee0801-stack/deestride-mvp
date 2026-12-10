from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RiskRule(SQLModel, table=True):
    __tablename__ = "risk_rules"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = ""
    risk_level: str = Field(default="medium")
    trigger_keywords: Optional[str] = None
    condition_text: Optional[str] = None
    response_template: Optional[str] = None
    action: str = Field(default="continue")
    enabled: bool = Field(default=True)
    priority: int = Field(default=0)
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)
