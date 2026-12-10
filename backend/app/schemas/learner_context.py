from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ContextSummaryUser(BaseModel):
    nickname: str = ""
    current_stage: Optional[str] = None
    training_day: int = 0


class ContextSummaryCheckin(BaseModel):
    pain_score: Optional[int] = None
    mood: Optional[str] = None
    note: Optional[str] = None
    risk_level: Optional[str] = None
    training_day: Optional[int] = None
    checkin_date: Optional[str] = None


class ContextSummaryTrainingLog(BaseModel):
    title: str = ""
    pain_before: Optional[int] = None
    pain_after: Optional[int] = None
    swelling_change: Optional[str] = None
    instability_status: Optional[str] = None
    completion_status: Optional[str] = None
    stage: Optional[str] = None
    content: Optional[str] = None
    created_at: Optional[datetime] = None


class ContextSummaryAssessment(BaseModel):
    assessment_type: str = ""
    score: Optional[int] = None
    result_summary: Optional[str] = None
    risk_flag: bool = False
    created_at: Optional[datetime] = None


class ContextSummaryCoachReply(BaseModel):
    content: str = ""
    coach_name: str = ""
    related_type: str = ""
    created_at: Optional[datetime] = None


class ContextSummaryStageContent(BaseModel):
    title: str = ""
    stage: Optional[str] = None
    content: Optional[str] = None


class LearnerContextSummaryResponse(BaseModel):
    user: ContextSummaryUser
    latest_checkin: Optional[ContextSummaryCheckin] = None
    latest_training_log: Optional[ContextSummaryTrainingLog] = None
    latest_assessment: Optional[ContextSummaryAssessment] = None
    latest_coach_reply: Optional[ContextSummaryCoachReply] = None
    stage_training_content: list[ContextSummaryStageContent] = Field(default_factory=list)
    today_plan_available: bool = False
    today_plan_summary: str = ""
    missing_fields: list[str] = Field(default_factory=list)
    coach_summary: list[str] = Field(default_factory=list)
    risk_signal_summary: str = ""
