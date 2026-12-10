from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nickname: str
    phone: Optional[str]
    role: str
    current_stage: Optional[str]
    training_day: int
    created_at: datetime
    updated_at: datetime


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nickname: Optional[str] = None
    phone: Optional[str] = None


class UserStatusResponse(BaseModel):
    user_id: int
    today_checked_in: bool
    current_stage: str
    consecutive_days: int
    latest_pain_score: Optional[int] = None
    latest_checkin_date: Optional[str] = None
    has_assessment: bool
    total_checkins: int = 0
    total_training_logs: int = 0


class UserAdminListItem(UserRead):
    today_checked_in: bool = False
    consecutive_days: int = 0
    latest_pain_score: Optional[int] = None
    latest_checkin_date: Optional[str] = None
    has_assessment: bool = False
    display_stage: str = "待评估"


class CreateTestStudentRequest(BaseModel):
    """Coach creates a test/learner account with rule-based username."""

    display_name: str
    phone: str


class CreateTestStudentResponse(BaseModel):
    user: UserRead
    username: str
    message: str
    temporary_password: str


class AdminResetPasswordResponse(BaseModel):
    user_id: int
    username: str
    message: str
    temporary_password: str
