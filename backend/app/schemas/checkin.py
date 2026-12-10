from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class CheckinCreate(BaseModel):
    user_id: int
    training_day: int = 0
    pain_score: Optional[int] = None
    mood: Optional[str] = None
    note: Optional[str] = None
    risk_level: str = "normal"
    checkin_date: Optional[str] = None


class CheckinRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    training_day: int
    pain_score: Optional[int]
    mood: Optional[str]
    note: Optional[str]
    risk_level: str
    checkin_date: Optional[str] = None
    created_at: datetime
