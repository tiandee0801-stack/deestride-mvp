from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from backend.app.schemas.coach_reply import CoachReplyRead, UtcTimestamp


class RiskTicketCreate(BaseModel):
    user_id: int
    source_type: str = "manual"
    source_id: int | None = None
    title: str
    description: str | None = None
    risk_level: str = "medium"
    status: str = "open"
    assigned_to: str | None = None


class RiskTicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    risk_level: Optional[str] = None
    status: Optional[str] = None
    assigned_to: Optional[str] = None


class RiskTicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    source_type: str
    source_id: int
    title: str
    description: Optional[str]
    risk_level: str
    status: str
    assigned_to: Optional[str]
    created_at: UtcTimestamp
    updated_at: UtcTimestamp
    user_nickname: Optional[str] = None
    user_phone: Optional[str] = None
    display_user_name: Optional[str] = None


TicketStatus = Literal["open", "processing", "replied", "closed"]
TicketSubmission = Literal["not_requested", "created", "failed", "not_recorded"]


class CoachReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    log_id: Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
    training_task_id: Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)] | None = None


class CoachReviewReceipt(BaseModel):
    ticket_id: int
    status: TicketStatus
    created: bool


class RiskTicketDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["reply", "close"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)] | None = None

    @model_validator(mode="after")
    def validate_content(self):
        if self.action == "reply" and self.content is None:
            raise ValueError("reply content is required")
        if self.action == "close" and self.content is not None:
            raise ValueError("closing a ticket does not send a reply")
        return self


class LearnerTicketSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_type: str
    title: str
    risk_level: str
    status: TicketStatus
    created_at: UtcTimestamp
    updated_at: UtcTimestamp


class LearnerTicketDetail(LearnerTicketSummary):
    description: str | None = None
    replies: list[CoachReplyRead]


class RiskTicketDetail(RiskTicketRead):
    replies: list[CoachReplyRead]
