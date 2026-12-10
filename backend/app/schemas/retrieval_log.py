from datetime import datetime
from typing import Literal, Optional, Union

from pydantic import BaseModel, Field


class FaqSourceSummary(BaseModel):
    type: Literal["faq"] = "faq"
    title: str


class KnowledgeSourceSummary(BaseModel):
    type: Literal["knowledge"] = "knowledge"
    title: str
    section: Optional[str] = None


class RiskRuleSourceSummary(BaseModel):
    type: Literal["risk_rule"] = "risk_rule"
    title: str


class UnknownSourceSummary(BaseModel):
    type: Literal["unknown"] = "unknown"
    title: str = "未知来源"


SourceSummary = Union[
    FaqSourceSummary,
    KnowledgeSourceSummary,
    RiskRuleSourceSummary,
    UnknownSourceSummary,
]


class RetrievalLogListItem(BaseModel):
    id: int
    user_id: Optional[int] = None
    user_nickname: Optional[str] = None
    query: str = ""
    answer_summary: str = ""
    final_answer_type: Optional[str] = None
    retrieval_method: Optional[str] = None
    intent: Optional[str] = None
    risk_level: Optional[str] = None
    similarity_score: Optional[float] = None
    created_at: datetime
    has_ticket: bool = False
    ticket_status: Optional[str] = None
    source_summaries: list[SourceSummary] = Field(default_factory=list)
