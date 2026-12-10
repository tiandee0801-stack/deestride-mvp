from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from backend.app.schemas.risk_ticket import TicketStatus, TicketSubmission


class AskRequest(BaseModel):
    query: str
    user_id: Optional[int] = None
    conversation_id: Optional[int] = None
    training_task_id: int | None = Field(default=None, gt=0, le=2_147_483_647)


class AskTrainingContext(BaseModel):
    id: int
    title: str


class AskReference(BaseModel):
    title: str
    locator: str
    doi: str | None = None
    url: str | None = None
    pdf_page_start: int | None = None
    pdf_page_end: int | None = None


class AskSource(BaseModel):
    doc_id: int
    chunk_id: int
    title: str
    section_title: Optional[str] = None
    score: float
    references: list[AskReference] = Field(default_factory=list)


class AskHistoryItem(BaseModel):
    id: int
    query: str
    answer: str
    final_answer_type: Optional[str] = None
    retrieval_method: Optional[str] = None
    risk_level: Optional[str] = None
    ticket_id: int | None = None
    ticket_status: TicketStatus | None = None
    ticket_submission: TicketSubmission | None = None
    sources: list[AskSource] = Field(default_factory=list)
    guidance_references: list[AskReference] = Field(default_factory=list)
    created_at: datetime


class AskResponse(BaseModel):
    answer: str
    final_answer_type: str
    retrieval_method: str
    risk_level: Optional[str] = None
    matched_qa_id: Optional[int] = None
    matched_chunk_ids: list[int] = Field(default_factory=list)
    similarity_score: Optional[float] = None
    ticket_id: Optional[int] = None
    ticket_status: TicketStatus | None = None
    ticket_submission: TicketSubmission | None = None
    sources: list[AskSource] = Field(default_factory=list)
    guidance_references: list[AskReference] = Field(default_factory=list)
    log_id: Optional[int] = None
