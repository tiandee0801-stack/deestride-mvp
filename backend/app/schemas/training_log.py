from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class TrainingLogCreate(BaseModel):
    user_id: int
    title: str = ""
    content: Optional[str] = None
    media_url: Optional[str] = None
    pain_before: Optional[int] = None
    pain_after: Optional[int] = None
    swelling_change: str = "none"
    instability_status: str = "none"
    completion_status: str = "completed"
    stage: str = "recover"


class TrainingLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    content: Optional[str]
    media_url: Optional[str]
    pain_before: Optional[int]
    pain_after: Optional[int]
    swelling_change: str = "none"
    instability_status: str = "none"
    completion_status: str = "completed"
    stage: str = "recover"
    created_at: datetime
