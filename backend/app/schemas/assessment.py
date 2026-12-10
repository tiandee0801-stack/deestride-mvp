from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class AssessmentCreate(BaseModel):
    user_id: int
    assessment_type: str = ""
    score: Optional[int] = None
    result_summary: Optional[str] = None
    risk_flag: bool = False


class AssessmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    assessment_type: str
    score: Optional[int]
    result_summary: Optional[str]
    risk_flag: bool
    created_at: datetime
    user_nickname: Optional[str] = None
    user_phone: Optional[str] = None
    display_user_name: Optional[str] = None
