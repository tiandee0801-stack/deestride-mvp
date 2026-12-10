from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RetrievalLog(SQLModel, table=True):
    __tablename__ = "retrieval_logs"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="user.id")
    conversation_id: Optional[int] = None
    query: str = ""
    rewritten_query: Optional[str] = None
    intent: Optional[str] = None
    risk_level: Optional[str] = None
    risk_rule_id: Optional[int] = Field(default=None, foreign_key="risk_rules.id")
    matched_qa_id: Optional[int] = Field(default=None, foreign_key="faq.id")
    matched_chunk_ids: Optional[str] = None
    similarity_score: Optional[float] = None
    retrieval_method: Optional[str] = None
    rerank_scores: Optional[str] = None
    final_answer_type: Optional[str] = None
    answer: Optional[str] = None
    feedback: Optional[str] = None
    ticket_id: Optional[int] = Field(default=None, foreign_key="risk_ticket.id")
    created_at: datetime = Field(default_factory=_utc_now)
